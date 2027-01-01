# FAQ

**Will it get me a job?**
It does the applying. What an employer does next is outside its control, so it does not promise replies or interviews.

**Is it a mass applier?**
No. It reads the whole job description first and turned down 6,000 of the 8,188 postings it read to 2026-12-31. Every
application gets its own resume from your facts. More than half of the employers (451 of 740) received one application, and the
default limit is five per company in any 30 days.

**How fast is it?**
In December 2026 it sent 15.1 applications per active hour for one user on one machine; the average since October is
11.5. See [Metrics](Metrics.md) for what counts as an active hour.

**Do I have to watch it?**
Not the whole time. You start it, and it runs in the background. Some questions, sign-ins and CAPTCHAs still need you.

**Does it use an LLM to write answers?**
No. Resumes and drafted answers are assembled from the Fact Bank. That's what makes "nothing invented" checkable.

**Will it lie on a form to get through?**
No. Legal answers come only from the presets, anything unknown goes to you, and an airbag stops a submission whose
legal answers drift from the presets.

**Does it solve CAPTCHAs?**
No, and neither does Shadow. They're handed to you with the form filled.

**What happens when a form asks something only I can answer and I'm away?**
The engine calls you twice (5 minutes apart by default). If neither call is picked up, [Shadow](Shadow), your AI
delegate, answers as you from your presets and Fact Bank, remembers the answer, and retries the application. You
see what Shadow recommends on `/shadow` while the calls ring.

**Why only Greenhouse, Ashby, Lever and Workable?**
They publish public job APIs and have consistent forms. Workday needs an account: the desk makes and uses one from the vault. iCIMS needs one too; its adapter is planned with the
account created by you.

**How many applications a day?**
On the 71 days it sent anything, the median was 17 and the most was 90. Daily cap levels are 15/25/50/100/150 (`engine cap 0-4`); 1 per company per pass and at most 5 per company in any 30 days. The scheduler roughly
doubles throughput; bot flags and email codes are the usual limits.

**Where is my data?**
On your machine: `profile/` and `workspace/`, both git-ignored. CI blocks commits that would leak personal data.

**Can I see what it sent?**
Yes: the confirmation page (its URL and text), every question and answer, the facts each resume used, and every drafted answer.

**Does it run on its own?**
Not since v0.8. You start it; `workspace/STOP` stops it.


Related: [Home](Home.md) · [Architecture](Architecture.md) · [Discovery](Discovery.md) · [Fit gate](Fit-Gate.md) · [Tailoring](Tailoring.md) · [Apply engine](Apply-Engine.md) · [Email codes](Email-Codes.md) · [Outcomes](Outcomes-and-Learning.md) · [Platform](Platform.md) · [Metrics](Metrics.md)
