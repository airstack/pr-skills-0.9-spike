---
name: pr-setup
description: Use to verify a reviewed installation or prepare an approved update.
---

# Setup

Use `aos` for `.aos-pr-skills/aos` in your assigned checkout.

From the primary checkout, run `aos --operator setup doctor` and `aos --operator setup check`. Review the release notes and migration instructions with the director. Preview `aos --operator setup update --from <directory>`. Apply only the approved digest. Recheck plugins and compatibility. Installation leaves fleet data unchanged.
