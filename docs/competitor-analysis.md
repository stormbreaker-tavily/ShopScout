# Shopfront Scout: competitor analysis for first-time owners

**As of:** 2026-12-12 · **Test case:** a first-time owner opening an authentic Indian restaurant (tandoor, beer and wine) in Seattle
**Built with:** live Tavily runs. Every fact below links to the page it came from.

| Tavily skill | What it did here | Output in this folder |
|---|---|---|
| **Research** | Deep cited report on every license, permit and obligation (43 sources) | `reports/Indian restaurant Seattle compliance (Tavily Research raw).md` |
| **Search** | 30+ targeted searches, mostly limited to .gov domains, to check fees and fill gaps | `.tavily/*.json` (raw results) |
| **List** | Deduplicated table of 29 competitors and alternatives | `lists/Seattle new business compliance helpers.md` |
| **Entity** | Profiles of the key competitors from their own pages | `entities/Competitor profiles.md` |
| **Monitor** | 3 monitors with baselines saved (fee pages, competitor launches, permit news) | `monitors/` + `monitors/run_monitor.py` |

---

## 1. Summary

- **The problem is real and documented by the city itself.** Opening a restaurant in Seattle takes **63 steps and 16 forms** and averages **about one year** from construction permit application to final inspection, while restaurant net margins fell **from 4% to 1.5%** in 2024 ([Seattle Innovation & Performance](https://innovation-hub.seattle.gov/2025/12/20/small-business-support-demystifying-and-improving-small-business-permitting)). One owner called it "a black hole."
- **"Tell me which permits I need" is already crowded.** Homebase offers a **free** AI permit roadmap by address that "link[s] the official .gov source for each one" ([Homebase](https://www.joinhomebase.com/how-to-get-a-business-license-tool)). ApronPrep is restaurant-specific, has Seattle pages, says it "monitors city and state databases daily", and costs **$0–$40/month** ([ApronPrep](https://apronprep.ai/pricing)). A compliance checklist alone is not a winning pitch.
- **Official guides can be wrong, and so can the AI tools.** The City of Seattle's own restaurant permit page still says the health plan review costs **$444–$888**. King County's 2026 schedule says **$756 (remodel) or $1,008 (new construction) plus $252/hr** ([city page](https://www.seattle.gov/economic-development/start-a-business/food-business-handbook/permits) vs [KC fee schedule](https://cdn.kingcounty.gov/-/media/king-county/depts/dph/documents/health-safety/environmental-health/fees/food-establishment-fees-through-2026.pdf?rev=09ce3ebf747f42638de9b1c4aebfd151&hash=95431ACD5356F5C13071CCBC053B54A8)). An aggregator's Seattle restaurant page lists permits and fees that don't match any official page we read (section 4).
- **The open space:** no competitor found puts **money available, compliance, supply costs and competitor moves** into one cited brief for a specific address and cuisine, and none catches the city's own stale numbers. None of the city's eight handbook languages is South Asian.

---

## 2. The checklist: opening an Indian restaurant in Seattle

Ordered roughly by when a first-time owner should tackle each item. Plan for **3–6 months** of permitting after the lease; the city's own average is about a year from construction permit to final inspection.

### A. Before signing a lease
| Step | Why | Cost / time | Official source |
|---|---|---|---|
| Free SDCI permit coaching before you sign | Change of use, hood and grease interceptor needs can kill a site; assisted projects get permits **57% faster** | Free for qualifying small businesses | [SDCI small business permit services](https://buildingconnections.seattle.gov/2025/04/01/small-business-support-with-dedicated-permit-services) |
| Check zoning and whether a Master Use Permit is needed | Conditional use takes **5–7 months, $3,700–$5,000** | Land use coaching free, or $125 by appointment | [Seattle OED permits page](https://www.seattle.gov/economic-development/start-a-business/food-business-handbook/permits) |
| Pre-submittal meeting with King County Food Protection | The city "highly recommend[s]" it so your plan review is complete | Free | same |

### B. Register the business
| Step | Cost | Official source |
|---|---|---|
| Form an LLC or corporation with the WA Secretary of State (if not a sole proprietor) | State fee | [ORIA checklist](https://www.business.wa.gov/site/alias__business/949/checklist-opening-a-business.aspx) |
| WA Business License + UBI number via DOR Business Licensing Service (also registers sales tax; tick "hiring" to open L&I and ESD accounts) | **$50** to open; **$5** per trade name | [DOR processing fees](https://dor.wa.gov/open-business/apply-business-license/variable-business-license-processing-fees), [trade names](https://dor.wa.gov/manage-business/grow-business/register-trade-names) |
| Seattle Business License Tax Certificate | **$73** for 2026 (half if opening July 1 or later), +$10 per branch; expires Dec 31 | [Seattle 2026 BLTC application](https://www.seattle.gov/documents/Departments/CityFinance/Business%20Licenses/BLTC%20Application%20Packet-2026%20rate.pdf) |
| Federal EIN | Free | IRS |

Greater Seattle note: Bellevue, Redmond, Kent and other cities have their **own** city licenses. Seattle's page says to "check with each City individually" ([Seattle OED](https://www.seattle.gov/economic-development/start-a-business/food-business-handbook/restaurants)).

### C. Health permit (Public Health – Seattle & King County)
| Step | Cost / time | Official source |
|---|---|---|
| Food plan review before any construction | New construction **$1,008** (4 hr) / remodel **$756** (3 hr), then **$252/hr**; initial review can take **8–10 weeks** | [KC 2026 fees](https://cdn.kingcounty.gov/-/media/king-county/depts/dph/documents/health-safety/environmental-health/fees/food-establishment-fees-through-2026.pdf?rev=09ce3ebf747f42638de9b1c4aebfd151&hash=95431ACD5356F5C13071CCBC053B54A8), [KC permit page](https://kingcounty.gov/en/dept/dph/certificates-permits-licenses/food-business-permits/permanent-food-business-permit) |
| Annual food service permit (an Indian menu with cooking, cooling and reheating is most likely **Risk 3**; confirm with KC) | 51–150 seats: **$441 / $756 / $1,134** (Risk 1/2/3). Permit year runs Apr 1–Mar 31, prorated for the first year; late fees 10–30% | [KC 2026 fees](https://cdn.kingcounty.gov/-/media/king-county/depts/dph/documents/health-safety/environmental-health/fees/food-establishment-fees-through-2026.pdf?rev=09ce3ebf747f42638de9b1c4aebfd151&hash=95431ACD5356F5C13071CCBC053B54A8) |
| Pre-operational inspection | Book at least 1 week ahead | [KC permit page](https://kingcounty.gov/en/dept/dph/certificates-permits-licenses/food-business-permits/permanent-food-business-permit) |
| Food Worker Card for every food worker | **$10** each | [King County](https://kingcounty.gov/en/dept/dph/certificates-permits-licenses/food-worker-cards/food-worker-card) |
| Plumbing and gas permits (sinks, gas line for tandoor and range) | Through Public Health, not SDCI | [KC permit page](https://kingcounty.gov/en/dept/dph/certificates-permits-licenses/food-business-permits/permanent-food-business-permit) |

### D. Build-out, hood, tandoor and fire
| Step | Cost / time | Official source |
|---|---|---|
| SDCI construction permit (and change of use if the space wasn't a restaurant before) | Minor alterations ~24 hr; remodels 5–8 weeks; licensed architect required over **$75,000** of work | [Seattle OED permits page](https://www.seattle.gov/economic-development/start-a-business/food-business-handbook/permits) |
| SDCI mechanical permit with the **Commercial Kitchen Hood Worksheet** (Type I hood) | A **charcoal (solid-fuel) tandoor needs its own separate exhaust system**; it can't share the gas line's hood duct | [SDCI hood worksheet](https://www.seattle.gov/documents/Departments/SDCI/Forms/CommKitchenHoodWorksheet.pdf) |
| Seattle Fire Department hood suppression inspection | **$426** (pre-engineered system); K-class extinguisher required | [SFD construction inspections](https://www.seattle.gov/fire/business-services/construction-inspections) |
| Grease interceptor (FOG): required for any commercial kitchen with a KC food permit; suspended units need FOG Program approval first | Penalties **$250–$5,000**; clean at 25% full | [SPU FOG](https://www.seattle.gov/utilities/protecting-our-environment/sustainability-tips/fats-oils-and-grease-(fog)/fog-commercial-kitchens) |
| Sign/awning permit (sign over 5 sq ft or lit) | **$193.20** for first 32 sq ft; about 1 week | [SDCI sign permit](https://www.seattle.gov/sdci/permits/permits-we-issue-(a-z)/sign-awning-and-billboard-permit) |
| Sidewalk seating (optional) | Tables & chairs $146; sidewalk café $516 | [Seattle OED permits page](https://www.seattle.gov/economic-development/start-a-business/food-business-handbook/permits) |

### E. Beer and wine
| Step | Cost / time | Official source |
|---|---|---|
| WSLCB Restaurant Beer/Wine license (an endorsement on the state business license) | **$600/yr** for beer and wine ($300 each); minimum food service required; spirits $2,200–$2,700 | [WSLCB fees](https://lcb.wa.gov/licensing/retail_liquor_and_endorsement_description_and_fees_info) |
| Timeline | **60–90 days**, so file about 90 days before opening; local authority has 20 days to object; 14-day public notice posting | [WSLCB FAQ](http://lcb.wa.gov/licensing/applicant-faqs) |

### F. Hiring
| Step | Key numbers | Official source |
|---|---|---|
| Seattle minimum wage | **$21.30/hr** (2026), **$22.14/hr** (2027); tips don't count | [Seattle OLS](https://www.seattle.gov/laborstandards/ordinances/minimum-wage) |
| Paid Sick & Safe Time | 1 hr per 40 worked (1–49 FTEs); annual poster required | [Seattle OLS PSST](https://www.seattle.gov/laborstandards/ordinances/paid-sick-and-safe-time) |
| Secure Scheduling | **Does not apply** to a single new restaurant (500+ employees and 40+ locations only) | [Seattle OLS](https://www.seattle.gov/laborstandards/ordinances/secure-scheduling) |
| L&I workers' comp, ESD unemployment, Paid Family & Medical Leave (1.13% premium in 2026) | Opened through the state business license by ticking "hiring" | [L&I](https://lni.wa.gov/insurance/insurance-requirements/how-to-get-a-workers-compensation-account), [ESD](https://esd.wa.gov/employer-requirements/unemployment-taxes/how-we-determine-tax-rates), [PFML toolkit](https://paidleave.wa.gov/app/uploads/2021/12/Employer-Wage-Reporting-and-Premiums-Toolkit-v25.1-2026.06.26.pdf) |
| Free, private labor-standards help | 206-256-5297 | [Seattle OLS](https://laborstandards.seattle.gov/2025/09/30/office-of-labor-standards-announces-seattles-2026-minimum-wage) |

**Rough government fees to open** (beer/wine, 51–150 seats, Risk 3, remodel): about **$3,232** before construction, trade permits and contractors ($50 + $73 + $756+ plan review + $1,134 permit + $600 liquor + $426 hood inspection + $193 sign), plus $10 per food worker card. This is a sum of the official figures above; build-out costs are separate and much larger.

---

## 3. The competitors

### Five groups

| Group | Examples (from the List pass) | What they do well | Where they stop |
|---|---|---|---|
| **1. Government guides and advisors** | Seattle OED handbook, SDCI permit facilitation, DOR Licensing Wizard, ORIA checklist, KC plan guide, SBDC, SCORE, Library to Business | Free, authoritative, real humans (SDCI says **57% faster** permits) | Spread across 5+ agencies. The city's own page has a stale fee. Not personalized to a cuisine or address. Handbook in 8 languages, none South Asian |
| **2. AI permit finders** | **ApronPrep**, **Homebase** assistant, ZenBusiness Velo, SPIRITT, Bizzby | Personalized by address, fast, cheap or free | Compliance only. Accuracy depends on their data (see §4) |
| **3. Paid filing and compliance services** | Harbor Compliance (from $500), Avalara ($99 guidance / $499+ filing), LegalZoom | Will file for you | Built for multi-state companies. Avalara's Seattle restaurant text is generic |
| **4. Renewal trackers** | ExpiryEdge ($29–$199/mo), Copliancy | Keep you compliant after opening | Assume you already know your permits |
| **5. Content, consultants, associations** | Toast/FoodDocs/AmericanRightsGuide guides; Piedmont Avenue Consulting; Scout Services; WA Hospitality Association | Checklists, hands-on help, advocacy | Generic (content), or expensive and not scalable (consultants) |

### Head-to-head on what Shopfront Scout promises

✓ = stated on the competitor's own page · ✗ = the page describes the product and this isn't part of it · ? = not stated on pages read

| | Shopfront Scout (planned) | ApronPrep | Homebase assistant | ZenBusiness Velo | Seattle OED + SDCI | Harbor / Avalara |
|---|---|---|---|---|---|---|
| Personalized permit list by address | ✓ | ✓ | ✓ | ✓ (general) | ✗ (guides + human coaching) | ✓ |
| Links each item to an official source | ✓ | ✓ (downloads the gov form) | ✓ (.gov link each) | ? | ✓ (is the source) | ? |
| Restaurant/cuisine depth (e.g. tandoor exhaust) | ✓ (goal) | Restaurant-specific | ? | ✗ | Restaurant guides | ✗ |
| Live / monitored data | ✓ (Tavily) | ✓ "daily" | ? | Deadline alerts | Manual updates (stale fee found) | Compliance Core database |
| **Grants, loans and city money open now** | ✓ | ✗ | ✗ | ? | Separate OED pages | ✗ |
| **Competitor menu/price changes** | ✓ | ✗ | ✗ | ✗ | Business Decision Engine (research tool) | ✗ |
| **Supply cost spikes and recalls** | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Fills or files forms | ✗ (not planned) | ✓ | ✗ | ✓ (formation) | ✗ | ✓ |
| Price | ? | $0–$40/mo | Free | Free chat; $0–$299/yr packages | Free | $99–$500+ |

### The two direct competitors

**ApronPrep** ([about](https://apronprep.ai/about), [pricing](https://apronprep.ai/pricing)): restaurant compliance, "53 parallel AI authority experts", 157+ cities and 9,849 requirements, turns each permit into a fill-in form, $0/$20/$40 a month. It's the strongest product on compliance, and Shopfront Scout shouldn't try to beat it on form-filling.

**Homebase Business License & Permit Assistant** ([tool](https://www.joinhomebase.com/how-to-get-a-business-license-tool)): free, no account, about 3 minutes, sequenced roadmap with a .gov link per item and CSV export. It's a lead magnet for Homebase payroll and scheduling. Its pitch is almost word for word Shopfront Scout's compliance section, so expect a judge to ask "how is this different from Homebase?"

---

## 4. Accuracy findings: the evidence for "live and cited"

These came up while checking sources and are the best demo material:

1. **The City of Seattle's own guide has a stale fee.** [OED permits page](https://www.seattle.gov/economic-development/start-a-business/food-business-handbook/permits): plan review "$444–$888". [King County 2026 schedule](https://cdn.kingcounty.gov/-/media/king-county/depts/dph/documents/health-safety/environmental-health/fees/food-establishment-fees-through-2026.pdf?rev=09ce3ebf747f42638de9b1c4aebfd151&hash=95431ACD5356F5C13071CCBC053B54A8): $756 / $1,008 base + $252/hr. The city's range tops out at $888, but the county's *base* fee alone is $756 (remodel) or $1,008 (new construction), before any $252 hourly charges. King County has also already posted a [2027 fee schedule](https://cdn.kingcounty.gov/-/media/king-county/depts/dph/documents/health-safety/environmental-health/fees/2027/food-program-fees-through-2027.pdf?rev=c41aa40580494a99a25aa256f00285d1&hash=32BD6A0CB1FC2A3A95419A9F3CC571B1) with higher fees (0–12 seats, Risk 3: $945 → $979).
2. **An aggregator's Seattle page doesn't match the official sources.** [AmericanRightsGuide's Seattle restaurant page](https://americanrightsguide.com/business-compliance/seattle-wa/pizza-restaurant) (reviewed July 2026) calls the permit a "Washington Food Service License… $275–$425" and lists a "$150–$250 grease trap permit" from a "Seattle Utilities Department". The official pages read here describe a King County food service business permit with different fees ($441–$1,386) and a FOG Program approval with no permit fee listed ([SPU FOG](https://www.seattle.gov/utilities/protecting-our-environment/sustainability-tips/fats-oils-and-grease-(fog)/fog-commercial-kitchens)).
3. **Tavily Research's own gaps, closed with Search and Extract:**
   - It took the KC annual permit fees from a secondary site. Extracting the [KC 2026 PDF](https://cdn.kingcounty.gov/-/media/king-county/depts/dph/documents/health-safety/environmental-health/fees/food-establishment-fees-through-2026.pdf?rev=09ce3ebf747f42638de9b1c4aebfd151&hash=95431ACD5356F5C13071CCBC053B54A8) confirmed them ($441/$756/$1,134 for 51–150 seats).
   - It took the $50 state fee from a commercial guide. Confirmed on [dor.wa.gov](https://dor.wa.gov/open-business/apply-business-license/variable-business-license-processing-fees).
   - It reported a conflict over the Seattle license exemption ($2,000 vs $4,000). The [2026 city application](https://www.seattle.gov/documents/Departments/CityFinance/Business%20Licenses/BLTC%20Application%20Packet-2026%20rate.pdf) says **$4,000** from 2026. It doesn't apply to a restaurant with a Seattle location either way.

Lesson for the build: a single Research call isn't enough. The pipeline should be **Research → check every fee against the .gov page with Extract → Monitor that page.** This is something the competitors don't show they do.

---

## 5. Positioning for Shopfront Scout

**Reframe the pitch for first-time owners.** The current pitch (`Shopfront_Scout.md`) speaks to existing owners. For someone who has never run a business, lead with: *"Before you sign the lease, know the real cost, timeline and money available for your exact address and menu."*

What to emphasize, in order of how defensible it is:

1. **One brief, four live sections.** No competitor found combines grants and loans + compliance + supply costs + competitor moves. ApronPrep and Homebase stop at compliance.
2. **Catch stale official info.** Demo the plan review fee conflict: "the city's own page is out of date, and here's the county source." That shows Tavily Extract and Monitor doing something a static database or LLM can't.
3. **Depth for the specific cuisine and site.** A tandoor brings separate solid-fuel exhaust, a Risk 3 permit, a gas permit and a FOG interceptor. Generic tools stop at "you need a health permit."
4. **Pre-lease timing.** Point people to SDCI's free pre-lease coaching (57% faster permits). The city's research says owners sign leases "with little understanding of all the requirements."
5. **Language access (to validate).** The city's handbook covers 8 languages, none of them Hindi, Punjabi, Gujarati, Tamil, Telugu or Urdu. A Claude-generated brief in the owner's language would fill a gap. This hasn't been validated with users.

**Avoid:** claiming to be "the first AI permit checklist" (Homebase, ApronPrep, Velo and SPIRITT already exist), and promising to file forms.

**Likely judge question:** "Why not just use Homebase or ApronPrep?" Answer: they answer one question (permits). Shopfront Scout answers four, checks its fee numbers against the official pages, and watches them for changes.

---

## 6. What's still unconfirmed

- **Indoor charcoal tandoor rules**: no Seattle source found that covers indoor solid-fuel cooking beyond the SDCI worksheet's "separate exhaust" rule. SFD's solid-fuel permit conditions found are for outdoor cooking. Ask SFD (206-386-1450) before committing to charcoal vs gas.
- **SFD operational permit fee for a restaurant**: only a third-party range ($206–$1,450) was found.
- **Risk category** for a specific menu is set by King County, not self-assessed.
- **The Restaurant Success initiative's current status**: launch announcement found, current program not confirmed.
- **Competitor internals**: ApronPrep's Seattle page couldn't be extracted, so its Seattle numbers weren't checked. Launch dates, funding and user counts for ApronPrep and Homebase weren't found.
- The List is **not exhaustive**: South Asian business associations, Eastside city programs and local accountants/attorneys didn't come up in these searches.

## 7. Re-running the monitors

```bash
cd Hackathon1212 && set -a && . ./.env && set +a
.venv/bin/python monitors/run_monitor.py "monitors/Seattle restaurant fee pages"        # weekly
.venv/bin/python monitors/run_monitor.py "monitors/AI permit roadmap competitors"       # weekly
.venv/bin/python monitors/run_monitor.py "monitors/Seattle restaurant permitting news"  # daily
```
