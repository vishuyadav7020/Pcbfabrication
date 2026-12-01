/**
 * Policy drafts. DRAFTS ONLY: to be reviewed by a lawyer before launch.
 * Business details are pulled from site settings (placeholders for now).
 */
import type { ReactNode } from "react";
import { Link } from "react-router";

import type { Site } from "./seed";

type Doc = { title: string; summary: string; updated: string; body: (s: Site) => ReactNode };

const UPDATED = "1 December 2026";

const addr = (s: Site) => `${s.address_line1}, ${s.address_line2}, ${s.city}, ${s.state} ${s.pincode}`;

export const LEGAL_DOCS = {
  privacy: {
    title: "Privacy policy",
    summary: "How Tamric PCBs collects, uses, stores and deletes personal data under India's Digital Personal Data Protection Act, 2023.",
    updated: UPDATED,
    body: (s) => (
      <>
        <p>
          This policy explains how {s.legal_name} ("Tamric PCBs", "we", "us"), {addr(s)}, processes your personal data when you use
          our website and services. We act as a <em>Data Fiduciary</em> under the Digital Personal Data Protection Act, 2023
          ("DPDP Act") and the rules made under it.
        </p>

        <h2>1. What we collect</h2>
        <ul>
          <li><strong>Account details:</strong> email address, and optionally name, phone number and company.</li>
          <li><strong>Billing details:</strong> billing and shipping addresses, and GSTIN if you provide one.</li>
          <li><strong>Design files:</strong> Gerber, drill and related files you upload, and the specifications you choose.</li>
          <li><strong>Order records:</strong> quotes, orders, payments (we never see or store full card or UPI credentials), invoices and messages.</li>
          <li><strong>Technical data:</strong> IP address and basic logs needed for security and rate limiting. We use privacy-friendly analytics that do not track you across sites.</li>
        </ul>

        <h2>2. Why we use it (purpose)</h2>
        <ul>
          <li>To quote, manufacture, inspect and deliver your boards, and to provide support.</li>
          <li>To issue GST invoices and meet tax and accounting obligations.</li>
          <li>To send transactional emails about your quotes and orders.</li>
          <li>To keep the service secure and prevent abuse.</li>
        </ul>
        <p>We do not sell your personal data and we do not use your design files for any purpose other than fulfilling your order.</p>

        <h2>3. Consent</h2>
        <p>
          We process your personal data on the basis of the consent you give when you create an account, submit a form or place an
          order, and for legitimate uses permitted by the DPDP Act (for example, complying with law). You may withdraw consent at
          any time by emailing us; withdrawal does not affect processing already carried out, and we may be unable to complete
          an open order without the data it needs.
        </p>

        <h2>4. Who we share it with</h2>
        <ul>
          <li><strong>Partner fabrication factories</strong> receive your design files and specifications only. Economy-lane orders are made overseas, so those files are transferred outside India.</li>
          <li><strong>Couriers</strong> receive your name, phone number and delivery address.</li>
          <li><strong>Service providers</strong> (Data Processors) who host our website, store files, send email and process payments (e.g. Razorpay), under contracts that require them to protect your data.</li>
          <li><strong>Authorities</strong> where required by law.</li>
        </ul>

        <h2>5. How long we keep it (retention)</h2>
        <ul>
          <li>Design files: deleted 12 months after delivery, unless you choose to keep them for reorders.</li>
          <li>Invoices and accounting records: kept for the period required by GST and tax law (currently at least 8 years).</li>
          <li>Contact-form messages: up to 24 months.</li>
          <li>Account data: until you delete your account, then erased except where the law requires us to keep it.</li>
        </ul>

        <h2>6. Your rights</h2>
        <p>Under the DPDP Act you have the right to:</p>
        <ul>
          <li>obtain a summary of the personal data we hold about you and how it's processed;</li>
          <li>have inaccurate or incomplete data corrected and updated;</li>
          <li>have your data erased when it's no longer needed (subject to legal retention);</li>
          <li>nominate another person to exercise your rights if you die or become incapacitated;</li>
          <li>have your grievances addressed (see below).</li>
        </ul>
        <p>You'll be able to download or delete your data from your account dashboard, or email us to make a request.</p>

        <h2>7. Security</h2>
        <p>
          Files are stored privately and are only accessible through short-lived links to you and our staff. We use encryption in
          transit, access controls and logging. No system is perfectly secure; if a personal data breach occurs we'll notify
          you and the Data Protection Board of India as the law requires.
        </p>

        <h2>8. Children</h2>
        <p>Our services are for people aged 18 and over. We don't knowingly process children's data without verifiable parental consent.</p>

        <h2>9. Grievance officer</h2>
        <p>
          For any question, request or complaint about your personal data, contact our Grievance Officer at{" "}
          <a href={`mailto:${s.email}`}>{s.email}</a> or write to {addr(s)}. We aim to respond within 7 days and resolve within 30 days.
          If you're not satisfied, you may complain to the Data Protection Board of India.
        </p>

        <h2>10. Changes</h2>
        <p>We'll post updates on this page and, for significant changes, notify you by email.</p>
      </>
    ),
  },

  terms: {
    title: "Terms of service",
    summary: "The terms that apply when you request quotes and order PCBs from Tamric PCBs.",
    updated: UPDATED,
    body: (s) => (
      <>
        <p>
          These terms form an agreement between you and {s.legal_name} ("Tamric PCBs"). By creating an account, requesting a quote or
          placing an order you accept them.
        </p>

        <h2>1. What we do</h2>
        <p>
          Tamric PCBs is a PCB ordering and engineering service. We review your design files, arrange fabrication through partner
          factories in India (Express) or overseas (Economy), inspect the boards, and deliver them to you. We do not operate our
          own factory.
        </p>

        <h2>2. Quotes</h2>
        <ul>
          <li>Instant quotes are valid for 7 days and are based on the files and specifications you provide.</li>
          <li>If DFM review finds that your design needs a different specification than quoted (for example a smaller drill), we'll tell you the price difference before proceeding. You can accept, change the design or cancel for a full refund.</li>
          <li>Dispatch dates are estimates in working days and are not guaranteed.</li>
        </ul>

        <h2>3. Your design files</h2>
        <ul>
          <li>You confirm you have the right to use and manufacture the designs you upload.</li>
          <li>You remain the owner of your designs. You grant us and our partner factories a limited licence to use them only to fulfil your order.</li>
          <li>You are responsible for your design's electrical function. Our DFM review checks manufacturability, not whether your circuit works.</li>
        </ul>

        <h2>4. Payment and invoices</h2>
        <p>
          Prices are in Indian rupees and include GST where shown. Payment is due before fabrication, except for approved business
          customers on bank-transfer terms. A GST invoice is issued for every order.
        </p>

        <h2>5. Acceptable use</h2>
        <p>
          Don't upload malicious files, attempt to access other customers' data, overload the service, or order boards for unlawful
          purposes. We may refuse or cancel orders that breach these terms.
        </p>

        <h2>6. Liability</h2>
        <p>
          If boards have a manufacturing defect, our remedy is a remake or refund as set out in the{" "}
          <Link to="/legal/refunds">refund policy</Link>. To the extent permitted by law, our total liability for any order is
          limited to the amount you paid for it, and we're not liable for indirect losses such as lost profits or project delays.
          Nothing in these terms limits rights you have under the Consumer Protection Act, 2019.
        </p>

        <h2>7. Governing law</h2>
        <p>These terms are governed by the laws of India. Courts in Gurugram, Haryana have jurisdiction.</p>

        <h2>8. Contact</h2>
        <p>Questions about these terms: <a href={`mailto:${s.email}`}>{s.email}</a>.</p>
      </>
    ),
  },

  refunds: {
    title: "Refund and cancellation policy",
    summary: "When you can cancel a PCB order, and how remakes and refunds work for defective boards.",
    updated: UPDATED,
    body: (s) => (
      <>
        <h2>1. Cancelling an order</h2>
        <ul>
          <li><strong>Before DFM approval</strong> (status PENDING_DFM or DFM_ISSUES): cancel any time for a full refund.</li>
          <li><strong>After approval, before fabrication starts:</strong> full refund minus any charges the factory has already made (we'll tell you the amount).</li>
          <li><strong>Once fabrication has started</strong> (IN_FABRICATION or later): boards are custom-made, so orders can't be cancelled.</li>
        </ul>

        <h2>2. Defective boards</h2>
        <p>
          If your boards have a manufacturing defect (for example opens, shorts, wrong thickness or finish, or anything that doesn't
          match the approved files and specs), tell us within <strong>7 days of delivery</strong> with photos and a short description.
          After verification we'll either remake the affected boards at no cost or refund their value, at your choice.
        </p>
        <p>We can't accept claims for issues caused by the design itself (if it passed DFM as submitted), by assembly or soldering, or by misuse.</p>

        <h2>3. How refunds are paid</h2>
        <p>
          Refunds go back to the original payment method within 7 working days of approval. For bank-transfer orders we refund to
          the account you paid from. A GST credit note is issued for every refund.
        </p>

        <h2>4. Contact</h2>
        <p>Email <a href={`mailto:${s.email}`}>{s.email}</a> with your order number.</p>
      </>
    ),
  },

  shipping: {
    title: "Shipping policy",
    summary: "Where Tamric PCBs ships, how dispatch dates are calculated, and what to do if a parcel is late or damaged.",
    updated: UPDATED,
    body: (s) => (
      <>
        <h2>1. Where we ship</h2>
        <p>We ship to serviceable pincodes across India. Shipping costs are calculated from your delivery pincode and shown before you pay.</p>

        <h2>2. Dispatch dates</h2>
        <ul>
          <li><strong>Express (India):</strong> typically 3–6 working days from DFM approval.</li>
          <li><strong>Economy (overseas):</strong> typically 10–15 working days from DFM approval, including import and customs clearance.</li>
        </ul>
        <p>
          Working days are Monday to Saturday, excluding public holidays. The clock starts when your design is approved; time spent
          waiting for corrected files isn't counted. All dates are estimates.
        </p>

        <h2>3. Tracking</h2>
        <p>When your order ships you'll get an email with the courier name and tracking number, also shown in your dashboard.</p>

        <h2>4. Damaged or missing parcels</h2>
        <p>
          If the parcel looks damaged, take photos before opening it and tell us within 48 hours. If tracking shows no movement for 5
          working days, contact us and we'll chase the courier. Parcels lost in transit are remade or refunded.
        </p>

        <h2>5. Wrong address</h2>
        <p>Please check your address carefully. If a parcel is returned because of an incorrect address, re-shipping is charged at cost.</p>

        <h2>6. Contact</h2>
        <p>
          <a href={`mailto:${s.email}`}>{s.email}</a> · <a href={s.whatsapp_url}>WhatsApp {s.phone_display}</a>
        </p>
      </>
    ),
  },
} satisfies Record<string, Doc>;

export type LegalKey = keyof typeof LEGAL_DOCS;
