# Day 1 checklist

Do these in order. Parts marked YOU need your AWS account and cannot be done from here.

## A. Account safety (YOU, about 45 minutes)

- [ ] Sign in as the root user, enable MFA (authenticator app) on root.
- [ ] Create an admin user for daily work (IAM Identity Center is preferred, a plain IAM user with MFA also works). Stop using root after this.
- [ ] Enable IAM access to billing information for that admin user (Account settings).
- [ ] Open Billing, then Budgets. Create monthly cost budgets with email alerts at about INR 200, INR 500 and INR 800 (budgets may be in USD, so convert roughly).
- [ ] Turn on cost anomaly detection if it is offered on your account.
- [ ] Note which plan your account is on (free plan or paid plan with credits) and what it says about limits. Write it in `docs/original-design/cost-plan.md`.
- [ ] Choose one Region and use it for the whole project. Write it down: ____________

## B. Repository (YOU, about 20 minutes)

- [ ] Create an empty GitHub repository named `CloudGuardian`. Keep it private until Day 29.
- [ ] Unzip the starter, then in the folder run:
  ```
  git init
  git add .
  git commit -m "Day 1: scaffold repository and requirements"
  git branch -M main
  git remote add origin https://github.com/<your-username>/CloudGuardian.git
  git push -u origin main
  ```
- [ ] Install gitleaks (or enable GitHub secret scanning) so keys cannot be committed by accident.

## C. Writing (about 60 minutes)

- [ ] Read `docs/requirements.md` and edit anything that does not match what you want to build.
- [ ] Add the three diagrams planned for Day 2 to your notes list: application flow, incident flow, network design.

## D. Done when

- [ ] Root MFA on, admin user works, root unused
- [ ] Budget alerts confirmed by a test email or visible in console
- [ ] Repository pushed, no secrets in it
- [ ] `requirements.md` reviewed
- [ ] Cost ledger has its first row

## Tomorrow (Day 2)

Design day: application flow, incident-detection flow, networking design, trust boundaries, data model and access patterns. Come back and say "Day 2" and we will draft `architecture.md` together.
