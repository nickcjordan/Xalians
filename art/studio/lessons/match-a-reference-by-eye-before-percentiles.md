# match-a-reference-by-eye-before-percentiles

- Governs: sprite export, look
- Applies when: A finish setting is tuned so a render's tone statistics match a reference picture
- Status: current
- Creature: hypnopet
- Date: 2026-12-12
- Evidence: Hypnopet sprite run D (run sprites2), boards glow-depth-1.jpg and steadying-F22-1.jpg; coat round G diagnostic (run look6), glow-1.jpg. The export glow depth was set to 0.67 because it brought the darkest tenth, median and brightest tenth of the glowing fur to within a few levels of the approved glow pick (145/80/5, 218/135/36, 255/211/121 against 153/79/5, 215/133/27, 253/212/129). The shipped frames read blotchy: hard-edged dark brown islands on the crown, chest and haunch. The render before the finish was even gold (crown 206/108/26). At depth 0.25 the percentiles are further from the pick and the picture is closer to it

Percentiles say how much of each tone a picture has, not where it sits. A reference whose darks are a smooth gradient and a render whose darks are a few solid patches can share the same tenth percentile. Tune a finish by looking at the candidate beside the reference at delivery size first, and use the numbers only to describe the choice afterward. When a flaw shows after a finish step, compare the frame before and after that step before touching the stage upstream: here the coat was blamed for a fault the export made.
