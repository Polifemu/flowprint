# SOP — Invoice approval (Nordwind Components)

**Owner:** Accounts Payable  
**Version:** 4.2 — effective 2026-08-01  
**Scope:** supplier invoices received by email or through the supplier portal.

## Roles

| Role | Responsibility |
|---|---|
| AP clerk | Receives, extracts and registers the invoice; performs the 3-way match |
| Procurement | Resolves PO mismatches with the requester or the supplier |
| Cost-center manager | Approves invoices above the threshold |
| Treasury | Schedules the payment run |
| System | Archives the case and updates the ERP |

## Intended process

1. **Receive invoice** — the invoice arrives by email (`ap@nordwind.example`) or
   supplier portal. The clerk saves it in the AP inbox.
2. **Extract invoice data** — the clerk manually enters supplier, invoice number,
   date, amount, currency, PO number, VAT and payment terms into the ERP.
3. **Match with PO** — the clerk performs a 3-way match: invoice vs purchase order
   vs goods receipt. The match must be exact on supplier, PO, quantity and amount.
4. **Resolve mismatch** — if the match fails, procurement contacts the requester
   or the supplier. The clerk re-runs the match after the correction.
5. **Approve invoice** — invoices up to €5,000 are approved by the cost-center
   manager; above €5,000, a second approval is required. The manager reviews the
   invoice and the match result in the ERP.
6. **Schedule payment** — treasury includes the invoice in the next payment run
   (twice a week: Tuesday and Thursday).
7. **Archive** — the system archives the invoice, the match result and the
   approval trail. Retention: 10 years.

## Rules

- No payment without a successful 3-way match and an approval.
- Invoices above €5,000 require two approvals.
- A mismatch must be resolved by procurement, not by the AP clerk.
- Invoices older than 30 days are escalated to the AP manager.
- The payment term is `Net 30` unless the contract says otherwise.

## SLAs (intended)

| Step | Target |
|---|---|
| Extract and register | same day |
| 3-way match | same day |
| Mismatch resolution | 2 working days |
| Approval | 2 working days |
| Payment | next payment run |
| End-to-end | 7 working days |

## Exceptions

- **Missing PO** — the invoice is returned to the requester; the case is paused.
- **Price/quantity mismatch** — procurement resolves with the supplier; the
  invoice is re-matched.
- **Duplicate invoice** — the case is rejected and archived; AP notifies the supplier.
- **Goods not received** — the case waits for the goods receipt; no approval until
  the receipt is registered.

## Systems

- ERP: invoice, PO, goods receipt, approval trail.
- Email / supplier portal: intake.
- Shared drive: scanned invoices (legacy).
- Payment bank portal: payment run.
