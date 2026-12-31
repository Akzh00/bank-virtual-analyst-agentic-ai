Model: `gemini-3.5-flash-lite`. 40 answers, last one on 2026-12-31.

Tokens, time, AI calls and lookups are the middle value (median) for one question.

| Questions | Way | Right | Tokens | Seconds | AI calls | Lookups |
|---|---|---|---|---|---|---|
| easy | one at a time | 6 of 6 | 1,448 | 7.0 | 3 | 2 |
| easy | one script | 6 of 6 | 1,184 | 7.9 | 2 | 2 |
| medium | one at a time | 6 of 6 | 2,742 | 10.8 | 3 | 11 |
| medium | one script | 6 of 6 | 1,031 | 8.0 | 2 | 11 |
| hard | one at a time | 5 of 6 | 13,940 | 13.3 | 3 | 97 |
| hard | one script | 6 of 6 | 1,020 | 7.2 | 2 | 97 |
| no answer | one at a time | 2 of 2 | 1,137 | 10.3 | 2.5 | 1.5 |
| no answer | one script | 2 of 2 | 5,180 | 12.7 | 5.5 | 3 |
| all | one at a time | 19 of 20 | 2,536 | 11.0 | 3 | 9 |
| all | one script | 20 of 20 | 1,118 | 8.5 | 2 | 9 |

| Way | All tokens in | All tokens out | Right in each round |
|---|---|---|---|
| one at a time | 87,406 | 19,486 | 19 |
| one script | 27,278 | 3,686 | 20 |

**Wrong answers**

- h4, one at a time, round 1: said `ANSWER: 11; 815`, expected `2; 742`
