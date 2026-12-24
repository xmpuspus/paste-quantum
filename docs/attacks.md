# What could have helped in 20 real attacks

| Simple thing | Helps | Maybe | Cannot tell |
|---|---|---|---|
| A signature on a file, which shows who made it | 5 | 3 | 0 |
| A password manager, a second step at login, or updates | 4 | 0 | 3 |
| A separate copy of the data, to restore it | 3 | 0 | 0 |
| A call to a number that you already had | 3 | 0 | 0 |
| A signed list of files | 0 | 1 | 0 |
| A signed log | 0 | 0 | 2 |
| A check of a connection | 0 | 0 | 0 |

These are our judgments from public reports. They do not show that the victims would have used these tools.

One attack can count in more than one line. In 7 of the 20 cases, we cannot show that any of the seven things in our table helps.

## How each attack began, and what could have helped

| Nr | Attack and date | How it began | What could have helped |
|---|---|---|---|
| 1 | [Bank of Uganda](https://observer.ug/news/shs-60bn-bank-of-uganda-heist-trial-involving-finance-officials-begins/), 2024 | Court charges say that payment files were changed. The accused deny it. | Maybe a signature on the payment details |
| 2 | [C&M Software, Brazil](https://therecord.media/brazil-police-arrest-worker-theft), June 2025 | Police say that an employee sold their login to the thieves. | We cannot tell |
| 3 | [Crédit Mutuel Arkéa, France](https://www.clubic.com/actualite-645238-credit-mutuel-arkea-piratage-neuf-mises-en-examen-220-millions-euros.html), November 2026 | The bank says that the attack came through a supplier. | We cannot tell. The details are not public |
| 4 | [polyfill.io](https://sansec.io/research/polyfill-supply-chain-attack), a script on many websites, June 2024 | A new owner bought the web address. Then the script became harmful. | Maybe your own copy of the script, with a signed list of files |
| 5 | [chalk and debug](https://www.theregister.com/2025/09/08/dev_falls_for_phishing_email), parts of many programs, September 2025 | A false email took over the account of the maker. | A passkey or password manager, or a signature from the maker |
| 6 | [Shai-Hulud 2.0](https://www.wiz.io/blog/shai-hulud-2-0-ongoing-supply-chain-attack), a worm in parts of programs, November 2025 | The worm stole logins and used them to spread further. | Maybe a signature from the maker |
| 7 | [axios](https://github.com/axios/axios/issues/10636), a part of many programs, March 2026 | Harmful software on the maker's computer took over their account. | Maybe a signature from the maker |
| 8 | [TanStack](https://tanstack.com/blog/npm-supply-chain-compromise-postmortem), parts for websites, May 2026 | Attackers ran their code on the computer that publishes new versions. | A signature that the maker makes on another computer |
| 9 | [Change Healthcare, USA](https://www.healthcaredive.com/news/unitedhealth-change-attack-tech-takeaways/715274/), February 2024 | A stolen password was enough, without a second step at login. | A second step at login. A separate copy, to restore the data |
| 10 | [Askul, Japan](https://pdf.irpocket.com/C2678/PDLX/Lwee/XqJV.pdf), October 2025 | A contractor's stolen password worked without a second step at login. | A second step at login. A separate copy, to restore the data |
| 11 | [IDCF Cloud, Japan](https://www.idcf.jp/news/topics/20261027001), October 2026 | Attackers used a flaw in the login system for customers. | A separate copy, to restore the data |
| 12 | [A trading firm in Singapore](https://www.police.gov.sg/media-hub/news/2024/08/20240803_international_cooperation_leading_to_the_biggest_recovery_of_over_usd_40_mil), July 2024 | An email from a false supplier gave a new bank account. | A call to a number that the firm already had, or signed bank details |
| 13 | [City of Portland, USA](https://www.dailytidings.com/portland-recovers-6-7-million-paid-to-fraudster-who-posed-as-vendor-on-bull-run-water-project/), March 2025 | A false supplier got the bank account changed. | A call to a number that the city already had, or signed bank details |
| 14 | [City of Mobile, USA](https://mynbc15.com/news/local/mayor-multiple-warning-signs-missed-before-mobiles-147-million-loss), October 2026 | Emails from a false builder got the bank account changed. | A call to a number that the city already had, or signed bank details |
| 15 | [Customers of Snowflake](https://cloud.google.com/blog/topics/threat-intelligence/unc5537-snowflake-data-theft-extortion), a data service, spring 2024 | Old stolen passwords were enough, without a second step at login. | A password manager and a second step at login |
| 16 | [Coupang, South Korea](https://www.msit.go.kr/eng/bbs/view.do?sCode=eng&mPid=2&mId=4&bbsSeqNo=42&nttSeqNo=1221), 2025 | The ministry says that a former employee used a secret key. | None that we can show. Change such a key when its user leaves |
| 17 | [Canvas](https://admin.smc.edu/administration/information-technology/documents/InstructurebyCanvas-Incident-Fact-Sheet.pdf), a learning website, April and May 2026 | Attackers used flaws in the website through free teacher accounts. | None of the seven. Only the company could fix it |
| 18 | [911 S5](https://www.ic3.gov/PSA/2024/PSA240529), stopped in May 2024 | Free VPN apps and pirated programs let criminals use people's internet connections. | None of the seven. Do not install such programs |
| 19 | [BADBOX 2.0](https://www.ic3.gov/PSA/2025/PSA250605), 2025 | Cheap TV boxes came with harmful software, or got it during setup. | None of the seven. Buy Android devices that are Play Protect certified |
| 20 | [IPIDEA](https://cloud.google.com/blog/topics/threat-intelligence/disrupting-largest-residential-proxy-network), disrupted in January 2026 | Google says that apps secretly shared people's internet connections. | None of the seven. Avoid apps that pay you for your connection |

## How we chose the attacks

We picked 20 attacks from 2024 to 2026 from public reports. We left out thefts from crypto exchanges, and [a larger fraud with a false boss](https://en.ilsole24ore.com/art/the-former-head-of-fideuram-was-scammed-via-whatsapp-and-36-million-have-gone-missing-AJXuauOB) that a signature would not have shown. Our search can miss a bigger case.

Did we get a fact wrong? [Open an issue](https://github.com/xmpuspus/paste-quantum/issues) with a source.
