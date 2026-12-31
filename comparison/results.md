Model: `gemini-3.5-flash-lite`. 120 answers, last one on 2026-12-31.

Tokens, time, AI calls and lookups are the middle value (median) for one question.

| Questions | Way | Right | Tokens | Seconds | AI calls | Lookups |
|---|---|---|---|---|---|---|
| easy | one at a time | 18 of 18 | 1,448 | 4.9 | 3 | 2 |
| easy | one script | 18 of 18 | 1,169 | 2.3 | 2 | 2 |
| medium | one at a time | 18 of 18 | 2,748 | 4.9 | 3 | 11 |
| medium | one script | 18 of 18 | 1,031 | 3.9 | 2 | 11 |
| hard | one at a time | 14 of 18 | 13,973 | 8.2 | 3 | 97 |
| hard | one script | 18 of 18 | 1,060 | 3.4 | 2 | 97 |
| no answer | one at a time | 6 of 6 | 1,471 | 5.1 | 3 | 2 |
| no answer | one script | 6 of 6 | 4,452 | 8.3 | 5.5 | 3 |
| all | one at a time | 56 of 60 | 2,538 | 5.7 | 3 | 9 |
| all | one script | 60 of 60 | 1,152 | 3.9 | 2 | 9 |

| Way | All tokens in | All tokens out | Right in each round |
|---|---|---|---|
| one at a time | 266,324 | 56,635 | 19, 19, 18 |
| one script | 82,801 | 11,989 | 20, 20, 20 |

**Wrong answers**

- h1, one at a time, round 2: said `ANSWER: Georgetown; 146`, expected `Johor Bahru; 151`
- h1, one at a time, round 3: said `ANSWER: Georgetown; 133`, expected `Johor Bahru; 151`
- h4, one at a time, round 1: said `ANSWER: 11; 815`, expected `2; 742`
- h4, one at a time, round 3: said `ANSWER: 3; 698`, expected `2; 742`
