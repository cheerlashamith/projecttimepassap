# AVPMAS V3: Multi-URL Research Mode Validation Report

**Generated:** 2026-06-01 18:14:14 UTC


## Test A: Research Mode (1 URL)

- **Mode:** Research
- **URLs supplied:** 1
- **Execution time:** 4.96s
- **Transcripts succeeded:** 1/1
- **Research report fields:** hook_patterns, title_patterns, storytelling_structures, emotional_triggers, cta_patterns, thumbnail_patterns, pain_points, retention_techniques, recurring_themes, source_count, url_count
- **Total patterns extracted:** 19
- **Research score:** 50.0
- **Research confidence score:** 0.563
- **Synopsis topic:** AI creator tools
- **Hook candidates generated:** 5
- **Selected hook:** Stop editing manually — this one shift changes everything.
- **Script candidates generated:** 3
- **Selected script (truncated):** Here's how AI is quietly transforming the creator economy. First, let's look at ...
- **Thumbnail candidates generated:** 5
- **Selected thumbnail (truncated):** Split-frame thumbnail: left side shows stressed creator at desk, right side show...

## Test B: Research Mode (5 URLs)

- **Mode:** Research
- **URLs supplied:** 5
- **Execution time:** 8.96s
- **Transcripts succeeded:** 3/5
- **Research report fields:** hook_patterns, title_patterns, storytelling_structures, emotional_triggers, cta_patterns, thumbnail_patterns, pain_points, retention_techniques, recurring_themes, source_count, url_count
- **Total patterns extracted:** 19
- **Research score:** 50.0
- **Research confidence score:** 0.546
- **Synopsis topic:** AI creator tools
- **Hook candidates generated:** 5
- **Selected hook:** Stop editing manually — this one shift changes everything.
- **Script candidates generated:** 3
- **Selected script (truncated):** Here's how AI is quietly transforming the creator economy. First, let's look at ...
- **Thumbnail candidates generated:** 5
- **Selected thumbnail (truncated):** Split-frame thumbnail: left side shows stressed creator at desk, right side show...

## Test C: Autonomous Mode

- **Mode:** Autonomous
- **URLs supplied:** 0
- **Execution time:** 96.62s
- **Transcripts succeeded:** 0/0
- **Research score:** None
- **Research confidence score:** None
- **Synopsis topic:** None
- **Hook candidates generated:** 5
- **Selected hook:** Every top creator is using this tool, and you've never heard of it.
- **Script candidates generated:** 3
- **Selected script (truncated):** Here's how AI is quietly transforming the creator economy. First, let's look at ...
- **Thumbnail candidates generated:** 5
- **Selected thumbnail (truncated):** Split-frame thumbnail: left side shows stressed creator at desk, right side show...

## Comparison Table

| Metric | Test A: Research Mode (1 URL) | Test B: Research Mode (5 URLs) | Test C: Autonomous Mode |
|---|---|---|---|
| Mode | Research | Research | Autonomous |
| URLs supplied | 1 | 5 | 0 |
| Transcripts OK | 1 | 3 | 0 |
| Patterns extracted | 19 | 19 | 0 |
| Research score | 50.0 | 50.0 | None |
| Research confidence score | 0.563 | 0.546 | None |
| Hook candidates | 5 | 5 | 5 |
| Script candidates | 3 | 3 | 3 |
| Thumbnail candidates | 5 | 5 | 5 |
| Execution time (s) | 4.959157943725586 | 8.95814847946167 | 96.62318825721741 |

## Success Criteria

- ✅ Test A: Research Mode (1 URL): synopsis_data.topic set
- ✅ Test A: Research Mode (1 URL): research_confidence_score set
- ✅ Test A: Research Mode (1 URL): selected_hook set
- ✅ Test A: Research Mode (1 URL): selected_script set
- ✅ Test A: Research Mode (1 URL): selected_thumbnail set
- ✅ Test B: Research Mode (5 URLs): synopsis_data.topic set
- ✅ Test B: Research Mode (5 URLs): research_confidence_score set
- ✅ Test B: Research Mode (5 URLs): patterns extracted
- ✅ Test B: Research Mode (5 URLs): selected_hook set
- ✅ Test B: Research Mode (5 URLs): selected_script set
- ✅ Test B: Research Mode (5 URLs): selected_thumbnail set
- ✅ Test C: Autonomous Mode: selected_hook set
- ✅ Test C: Autonomous Mode: selected_script set
- ✅ Test C: Autonomous Mode: selected_thumbnail set

**Overall result: ✅ ALL PASS**