# AI features

Empty in Phase 1. When AI features are added, every call to an AI service goes through this
package, so that these happen in one place:

- check the client's `ai_consent` before using any of their data;
- remove personal details before sending text;
- record each call in an AI log;
- save results only as drafts that the counsellor reviews and signs.
