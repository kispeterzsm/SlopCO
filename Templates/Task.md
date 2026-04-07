---
id: task-<% tp.date.now('YYYY-MM-DD') %>-<% tp.system.prompt('Task number (e.g., 001)?') %>
status: pending
assigned_to: <% tp.system.prompt('Assign to? (manager/researcher/developer/channel-name)') %>
created_by: <% tp.system.prompt('Created by? (manager/human)') %>
priority: <% tp.system.prompt('Priority? (urgent/high/normal/low)') %>
depends_on: []
created: <% tp.date.now('YYYY-MM-DDTHH:mm:ss') %>
updated: <% tp.date.now('YYYY-MM-DDTHH:mm:ss') %>
tags: [task]
---

## Objective

What needs to be done and why.

## Deliverables

- [ ] 
- [ ] 

## Context

Background info, links to relevant research or specs.

## Agent Notes

_(agents append their progress notes here)_
