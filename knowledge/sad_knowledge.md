# SAD Knowledge Sheet (for the counselor's prompt)

This sheet is injected into the planning prompt and the counselor prompt.
It is the "facts" layer; the CBT method lives in the prompts. Keep it short:
everything here competes with the dialogue for the model's attention.
Later this file becomes the source documents for RAG.

## 1. What SAD is
- Seasonal affective disorder (SAD) is depression with a recurring seasonal
  pattern; symptoms last roughly 4-5 months of the year. [NIMH]
- In DSM-5 it is NOT a separate diagnosis. It is the specifier
  "with seasonal pattern" on recurrent major depressive disorder
  (or bipolar I/II). [DSM-5]
- Core requirements of the specifier: episodes start at a regular time of
  year; full remission (or a switch) also happens at a characteristic time
  of year; this pattern held for the last 2 years with no non-seasonal
  episodes; seasonal episodes clearly outnumber non-seasonal ones over the
  lifetime. A seasonal stressor (e.g., being unemployed every winter) does
  not count. [DSM-5]
- Winter pattern (more common): starts late fall / early winter, lifts in
  spring-summer. Summer pattern is less common. [NIMH]
- SAD follows daylight, not the calendar, so it is different from the
  "holiday blues". [NIMH]

## 2. Symptoms
- General depressive symptoms: persistent sad/empty mood, hopelessness,
  irritability, guilt or worthlessness, loss of interest, fatigue, poor
  concentration, sleep and appetite changes, thoughts of death or suicide. [NIMH]
- Winter-pattern specific: oversleeping (hypersomnia), overeating with
  carbohydrate craving and weight gain, social withdrawal ("hibernating"). [NIMH]
- Summer-pattern specific: insomnia, poor appetite and weight loss,
  restlessness, anxiety. [NIMH]

## 3. Who and why
- Typical onset in young adulthood; more common in women; more common the
  farther a person lives from the equator. [NIMH]
- Proposed mechanisms (still being researched): less daylight disrupts the
  circadian rhythm; reduced serotonin activity; too much melatonin in winter
  (sleepiness); low vitamin D. [NIMH]
- Negative thoughts about the season are common in SAD; it is not yet clear
  whether they are a cause or a result. CBT-SAD targets them directly. [NIMH]

## 4. Treatments (for the counselor's awareness, NOT to prescribe)
- Light therapy: a light box of about 10,000 lux, roughly 30-45 min each
  morning, fall to spring. Some eye conditions and photosensitizing
  medications need medical supervision. [NIMH]
- CBT-SAD: in the main trial, 12 group sessions over 6 weeks (two 90-min
  sessions per week). It worked about as well as light therapy in the acute
  phase (remission ~47-48% for both on the clinician-rated scale). [Rohan 2016]
  A follow-up suggested CBT's benefit lasted longer the next winter. [NIMH]
- Antidepressants (e.g., SSRIs; extended-release bupropion for prevention)
  and vitamin D (mixed evidence) are medical treatments. [NIMH]
- Because onset is predictable, starting treatment before the season can
  help people with a history of SAD. [NIMH]

## 5. The three CBT-SAD components used in this system
- Psychoeducation: help the client understand the seasonal pattern and the
  link between daylight, sleep, energy and mood, so the symptoms make sense
  and feel less like a personal failure.
- Behavioral activation: counter winter "hibernation" by monitoring activity
  and scheduling small, concrete pleasant or mastery activities (indoor or
  outdoor) that fit winter conditions. [NIMH]
- Cognitive restructuring: identify and re-evaluate season-related negative
  thoughts, e.g. "Winter is unbearable", "There is nothing to do until
  spring", "I always fall apart in winter, so why try". [NIMH]

## 6. Local context (Taiwan)
- Winter-pattern SAD rises with latitude, so classic clinical SAD is less
  common at Taiwan's latitude than in northern Europe or North America.
  Many users will show milder, sub-clinical "winter low mood" rather than
  clinical SAD; this system targets that milder range.
- Northern Taiwan winters tend to be cloudy and rainy, so low daylight can
  come from weather as well as shorter days. (Check with local data before
  stating specifics to users.)

## Sources
- NIMH, "Seasonal Affective Disorder": https://www.nimh.nih.gov/SAD
- DSM-5 seasonal pattern specifier (summary): https://www.psychdb.com/mood/1-depression/seasonal-affective-disorder
- Rohan KJ et al. (2016). Randomized trial of CBT-SAD vs light therapy, acute outcomes. Am J Psychiatry. https://psychiatryonline.org/doi/abs/10.1176/appi.ajp.2015.14101293
- Rohan KJ. Coping with the Seasons: Therapist Guide (CBT-SAD manual). Oxford University Press. https://academic.oup.com/book/40360
