---
name: support-knowledge-lookup
description: Use only on explicit request. Find support guidance in an authorized knowledge base and distinguish current, applicable answers from gaps or conflicts.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Find a supported answer in a knowledge base

Use only on explicit request.

Extract the question, product, version, plan and region when relevant. Search
an authorized collection using the exact feature or error first, then its
aliases and older names. Check whether the available search covers titles,
body text or both. Record inaccessible pages, missing pagination and limits.

Open the strongest candidates and check the relevant heading, prerequisites,
exceptions and linked replacements. For each material claim, capture the page
title, section, stable reference, effective date if known and applicable
version. Prefer the policy governing the actual case. A recent edit alone
cannot settle a conflict.

For example, a migration article for new accounts may have a later edit date
than the instructions for existing accounts. Verify the account cohort before
recommending either path. If both appear to govern the same case and disagree,
quote the disputed rule briefly for the reviewer and identify who can resolve it.

Return an internal evidence list and a separate proposed reply. Include only
customer-shareable information and links in the reply. If coverage is partial,
answer the supported part and identify the remaining question. For an empty
search, report the scope checked and the next useful query or owner. Do not
infer that a feature is unavailable because the search returned no matches.
