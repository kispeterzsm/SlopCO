"""SLURM integration for AAU AI-LAB GPU cluster.

Submits TTS jobs to the AI-LAB cluster for GPU-accelerated inference.
Designed for use with Singularity/Apptainer containers as required by AI-LAB.

Usage:
    1. SSH into AI-LAB: ssh <aau-id>@ai-lab.aau.dk
    2. Build/pull container with F5-TTS dependencies
    3. Submit jobs via this module or use the generated batch scripts

See: https://hpc.aau.dk/ai-lab/
"""

from __future__ import annotations

import logging
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

SLURM_TEMPLATE = """\
#!/bin/bash
#SBATCH --job-name={job_name}
#SBATCH --output={log_dir}/%j.out
#SBATCH --error={log_dir}/%j.err
#SBATCH --partition={partition}
#SBATCH --gres=gpu:{num_gpus}
#SBATCH --cpus-per-task={cpus}
#SBATCH --mem={mem}
#SBATCH --time={time_limit}

# AAU AI-LAB uses Singularity/Apptainer containers
# Container should have: Python 3.12+, PyTorch, F5-TTS, soundfile
singularity exec --nv {container_path} \\
    python -c "
import sys
sys.path.insert(0, '{project_root}')
from src.pipeline.voiceover.f5_tts import F5TTSProvider
from src.pipeline.voiceover.providers import VoiceConfig
from pathlib import Path
import asyncio
import json

provider = F5TTSProvider(device='{device}')
voice = VoiceConfig(**json.loads('{voice_config_json}'))

result = asyncio.run(provider.synthesize(
    text=Path('{input_text_path}').read_text(),
    voice=voice,
    output_path=Path('{output_audio_path}'),
))

# Write timestamps to JSON for the pipeline to pick up
timestamps = [{{'word': t.word, 'start': t.start, 'end': t.end}} for t in result.timestamps]
Path('{output_timestamps_path}').write_text(json.dumps({{
    'audio_path': str(result.audio_path),
    'timestamps': timestamps,
    'sample_rate': result.sample_rate,
    'duration': result.duration,
}}))
"
"""


@dataclass
class SlurmConfig:
    """SLURM job configuration for AI-LAB."""

    partition: str = "gpu"
    num_gpus: int = 1
    cpus: int = 4
    mem: str = "16G"
    time_limit: str = "00:30:00"
    container_path: str = "f5tts.sif"
    device: str = "cuda"
    project_root: str = ""
    log_dir: str = "slurm_logs"


def generate_slurm_script(
    input_text_path: Path,
    output_audio_path: Path,
    output_timestamps_path: Path,
    voice_config_json: str,
    config: SlurmConfig | None = None,
) -> str:
    """Generate a SLURM batch script for F5-TTS inference.

    Args:
        input_text_path: Path to text file with narration.
        output_audio_path: Where to save generated audio.
        output_timestamps_path: Where to save timestamps JSON.
        voice_config_json: JSON string of VoiceConfig fields.
        config: SLURM configuration.

    Returns:
        SLURM batch script content.
    """
    if config is None:
        config = SlurmConfig()

    return SLURM_TEMPLATE.format(
        job_name=f"slopco-tts-{output_audio_path.stem}",
        log_dir=config.log_dir,
        partition=config.partition,
        num_gpus=config.num_gpus,
        cpus=config.cpus,
        mem=config.mem,
        time_limit=config.time_limit,
        container_path=config.container_path,
        project_root=config.project_root,
        device=config.device,
        input_text_path=input_text_path,
        output_audio_path=output_audio_path,
        output_timestamps_path=output_timestamps_path,
        voice_config_json=voice_config_json,
    )


def submit_slurm_job(script_content: str) -> str:
    """Write script to temp file and submit via sbatch.

    Returns:
        SLURM job ID.

    Raises:
        RuntimeError: If sbatch fails.
    """
    with tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False) as f:
        f.write(script_content)
        script_path = f.name

    logger.info("Submitting SLURM job: %s", script_path)

    result = subprocess.run(
        ["sbatch", script_path],
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(f"sbatch failed: {result.stderr.strip()}")

    # sbatch output: "Submitted batch job 12345"
    job_id = result.stdout.strip().split()[-1]
    logger.info("SLURM job submitted: %s", job_id)
    return job_id


def check_job_status(job_id: str) -> str:
    """Check SLURM job status via squeue.

    Returns:
        Job state string (PENDING, RUNNING, COMPLETED, FAILED, etc.)
    """
    result = subprocess.run(
        ["squeue", "-j", job_id, "-h", "-o", "%T"],
        capture_output=True,
        text=True,
        check=False,
    )
    status = result.stdout.strip()
    if not status:
        # Job no longer in queue — check sacct
        result = subprocess.run(
            ["sacct", "-j", job_id, "-n", "-o", "State", "--parsable2"],
            capture_output=True,
            text=True,
            check=False,
        )
        status = result.stdout.strip().split("\n")[0] if result.stdout.strip() else "UNKNOWN"
    return status
