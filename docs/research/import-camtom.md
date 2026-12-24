# Does Camtom offer a data export we can import? (public pages only)

Checked 2026-12-24 by reading Camtom's public website in the in-app browser. No login, no scraping, no
account, no app download. Nothing here is copied from Camtom; this is our own summary of what the pages say.

## What the public pages say

- Home page, https://camtom.in/ : lists "Reports: Exports your CA will thank you for" among the app screens.
  The page and its FAQ headings say nothing about exporting or importing clients, bookings or payments.
- Photography CRM page, https://camtom.in/photography-crm.html : says reports on revenue, expenses, profit per
  event and quotation conversion can be "exported to PDF or Excel", and that the Reports module covers sales,
  payments, quotations, expenses and team performance, "exported as PDF or Excel for your accountant".
  The same page lists customers, enquiries, quotations, orders, payments and crew, but states no export of
  those records and no import of data from other tools.
- Other public links (features, blog, privacy, terms, delete-account) were not read in full; the privacy
  policy and terms were not checked for a data-portability clause.
- A web search for a Camtom export or migration guide found nothing from Camtom. A comparison of what other
  tools publish (for example a Studio Ninja to Fotostudio migration page) does not apply to Camtom.

## Conclusion

- Camtom publishes **report** exports (PDF/Excel) meant for accountants. It does **not** publish a client,
  booking or payment export, and it does not publish the column layout of any Excel file.
- So we **cannot claim a Camtom import works**. Nothing in the importer is written to Camtom's format.
- What we support instead is a **generic spreadsheet import** (.xlsx or .csv, which is also what Google Sheets
  downloads as). The studio maps its own columns to our fields, so a Camtom report that happens to be
  tabular can be tried by mapping its columns by hand. That is unverified and is not promised.
- Galleries are not copied from anyone. Originals are re-linked from the studio's own Google Drive with the
  existing Drive Picker import.

## Open follow-up

If a studio sends us a real Camtom Excel report, check its columns and add a named preset to the mapping
step (a preset is just a header-to-field table, no code). Ask the studio for permission to use their file
and never keep their client data in the repository.
