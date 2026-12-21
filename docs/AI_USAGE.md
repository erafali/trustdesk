
# AI Usage Documentation

## Project: TrustDesk – AI Help Desk

This document records how AI tools are used during project development.

### Tools used

- Claude.ai: Code generation, implementation assistance and debugging.
- ChatGPT: Concept explanations, architecture review, code review and testing guidance.

### Development approach

AI-generated code is reviewed, understood and tested before being accepted into the project.

### AI mistakes and corrections

This section will record actual mistakes identified during development, how they were corrected and what was learned.
- The initial unsupported-file test used a nonexistent file, so the extractor returned "File not found" before checking the extension. Corrected the test by creating a temporary file using pytest's tmp_path fixture.

### Development log

| Date | Task | AI assistance | Review status |
|---|---|---|---|
| 2026-12-21 | Initial project setup | ChatGPT guidance | Completed |
| 2026-12-21 | Document extraction and six automated tests | Claude.ai code generation; ChatGPT review and debugging | Completed; 6 tests passed |
