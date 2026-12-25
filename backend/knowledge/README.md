# Travel knowledge base

Short city guides that the itinerary generator can search (RAG). One Markdown file per
city in `guides/`; each `##` section is one place or topic and becomes one search chunk.

## Rules for every guide
1. **No fact without a source.** Every section ends with a `Sources:` line of links.
2. **Prefer official sources**: government and monument sites, then news, then
   travel sites. Many travel sites show old prices.
3. **Record conflicts instead of hiding them.** If sources disagree, say so
   ("a few sources say it also closes on Saturdays").
4. **Say which city a place is in**, and list common mix-ups ("not in Jaipur").
5. **Prices for Indian and foreign visitors separately**, where they differ.
6. **Update `checked:`** in the front matter whenever you re-check a guide.
