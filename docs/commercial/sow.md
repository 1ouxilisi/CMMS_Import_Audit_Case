# CMMS Import Audit — Service Order / SOW (template)

> **Template, not legal advice.** Replace every `[bracketed]` field and have a lawyer review before use, especially for cross-border payment, tax and governing law.
>
> 中文使用说明：这是固定范围审计的短式服务订单模板。小单可直接用；跨境客户建议把管辖法律、付款币种、税费和数据处理条款单独确认。不要把它当成法律意见。

**Effective date:** [YYYY-MM-DD]  
**Provider:** [Hongxin Zhang / legal entity], [address], [email]  
**Client:** [Client legal name], [address], [contact email]  
**Service:** CMMS Import Audit  
**Order type:** [Triage / Full audit]  
**Fee:** [USD 99 / USD 490]  
**Payment:** [Payoneer / PayPal / bank transfer], [currency]

## 1. Scope

Provider will perform a read-only audit of one client-supplied CMMS/EAM export.

**Full audit (USD 490):**

- one CSV/XLSX file, up to **5,000 rows** and **400 part numbers**;
- field mapping check for asset ID, part/module, removal date, install date, TSN/CSN and note;
- comparison of the as-is table and the column-pair-swapped table;
- trust score before/after, usable-row count, issue counts and one-row evidence;
- one-page PDF report, `issues.csv`, and one 20-minute walkthrough.

**Triage (USD 99):**

- one CSV/XLSX file, up to **5,000 rows**;
- one-page summary with trust score, usable-row count, top issue types and one example;
- no `issues.csv` and no walkthrough unless separately agreed.

If the file exceeds the limits, Provider will quote a separate fee before starting.

## 2. Out of scope

- writing to, or changing, the client's CMMS/EAM or any source system;
- row-by-row manual cleaning or data entry;
- airworthiness, maintenance-release, regulatory, legal, tax or investment advice;
- PII handling, deletion or remediation in the client's systems;
- dashboards, integrations, model training, or ongoing monitoring, unless a separate order is signed.

## 3. Deliverables and timeline

Provider will deliver the draft within **two business days** after receiving a complete file, the required schema answers and cleared payment.

One revision round is included for report wording and factual corrections. A change of scope, a new file, or a re-run after the client changes the data is a new order.

## 4. Client responsibilities

Client confirms that:

- it has the right to share the file with Provider;
- the file is anonymized: asset IDs are pseudonymized, and names, emails, phone numbers, employee IDs, customer names and free-text notes containing people are removed;
- it will not send special-category or regulated personal data;
- it will answer schema questions within one business day;
- it will nominate one point of contact who can approve the final report.

## 5. Fees and payment

- Triage: **100% upfront**.
- Full audit: **50% on order, 50% on delivery**.
- Payment is due within **7 days** of invoice. Late amounts may accrue **1.5% per month** or the maximum permitted by law, whichever is lower.
- Bank, platform or currency-conversion fees are borne by Client.
- Taxes are the responsibility of the parties as required by law. Provider is not responsible for Client's withholding obligations.

## 6. Data handling

- Provider processes the file locally and does not upload it to a third-party AI or analytics service.
- Provider does not use Client data to train models or to create a public benchmark.
- Provider deletes the source file and working copies **30 days after final delivery**, unless Client asks in writing to retain them or a legal obligation requires retention.
- Provider may keep the final report and an anonymized issue summary for quality records.
- Each party will notify the other without undue delay if it becomes aware of a security incident affecting the other party's data.

## 7. Intellectual property

- Provider owns its pre-existing tools, code, methods, templates and verification harness.
- Provider grants Client a non-exclusive, non-transferable, internal-use license to the deliverables for the specific engagement.
- Client may not resell, sublicense, publish or use the deliverables as a standalone product without Provider's written consent.
- Provider may use an anonymized, aggregated description of the engagement (for example, "a 141-row sample audit") only with Client's prior written permission. No client name, logo or identifiable data will be used without permission.

## 8. Confidentiality

Each party will protect the other's non-public information with at least reasonable care and use it only for this engagement. This does not apply to information that is public, independently developed, or required to be disclosed by law. This section survives for **three years** after delivery.

## 9. Warranties and limits

Provider will perform the services with reasonable skill and care. Provider does **not** guarantee that the source data is accurate, complete or fit for a particular operational decision, and does not provide airworthiness, maintenance-release or regulatory sign-off.

To the maximum extent permitted by law:

- Provider's total liability under this order is limited to the fees actually paid for the affected service;
- neither party is liable for indirect, incidental, special or consequential damages, or lost profits or business interruption.

## 10. Termination

Either party may terminate for a material breach that is not cured within **7 days** after written notice. Client may stop the engagement at any time; Provider will invoice work performed up to that point. Fees for completed work are non-refundable.

## 11. Governing law and disputes

This order is governed by the laws of **[PRC / Client jurisdiction]**. The parties will first try to resolve a dispute through good-faith negotiation. If unresolved within **30 days**, the dispute will be submitted to **[court / arbitration institution and seat]**.

## 12. Entire agreement

This order, together with any annex the parties sign, is the entire agreement for the service. A signed PDF or an email approval that identifies the scope, fee and parties is valid.

**Provider:** ______________________  Date: __________

**Client:** ________________________  Date: __________
