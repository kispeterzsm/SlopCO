---
tags: [company, process, development]
---

# New Module Development Process

Follow this process when building a new pipeline module or major feature.

## Process

### 1. Research Phase
- Check if there's existing research in `02-Research/Tools/`
- If not, create a research task for the Research Department
- Wait for research findings before coding

### 2. Read the Spec
- Every pipeline module has a spec in `04-Pipeline/Modules/`
- The spec defines: inputs, outputs, interface contract, recommended tools
- If no spec exists, write one first and get it reviewed

### 3. Implementation
- Follow `07-Development/Coding Standards.md`
- Implement the `PipelineModule` interface from `src/pipeline/base.py`
- Abstract external services behind provider interfaces
- Use `src/core/config.py` for configuration
- Use `src/core/vault.py` for vault read/write operations

### 4. Testing
- Write tests in `tests/` mirroring the `src/` structure
- Test with sample inputs
- Verify the module integrates with the pipeline runner

### 5. Documentation
- Update the module spec if implementation differs
- Add the module to the registry in `src/pipeline/registry.py`
- Update `04-Pipeline/Pipeline Overview.md` if the pipeline flow changed

### 6. Integration
- Run the full pipeline end-to-end with the new module
- Verify output quality
- Log the integration test result

## Module Interface Contract

Every pipeline module must:
- Accept a `PipelineContext` and return an updated `PipelineContext`
- Have a `validate_input()` method that checks prerequisites
- Handle errors gracefully (log and raise, don't silently fail)
- Be stateless (all state lives in the context or vault)
- Be configurable via channel config (different channels may use different providers)
