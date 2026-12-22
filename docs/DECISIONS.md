# Decisions

Choices already made, newest first. Add a line when you make a new one.
[DESIGN.md](../DESIGN.md) says how the design works; this file says why.

## December 2026: the passbook redesign

- **Layout.** "Open book" (two facing pages, month tabs on the edge) was picked over
  "One ruled sheet", because it reads as a passbook at first glance. The large ringed
  "needs a look" amount comes from the other version.
- **Corners.** Softly rounded, 9 px on buttons and fields. This replaces the earlier
  rule of square buttons and 2 px cards.
- **Page colour.** Neutral white `#FAFAFA`. A warmer white read as cream beside copper.
- **Balance.** Counted from the first imported entry, since no opening balance is
  stored. The page says the bank's own balance may differ.
- **Running balance in SQL.** The database adds it up over the whole month before the
  page is cut to 50 entries, so it is right on every page. It is hidden for filters and
  for orders by amount.
- **One month at a time.** `/transactions` never loads every row. The exception is the
  first view after an import or a category change, when the forecast and marks are worked
  out again from all rows and then cached.
- **Marks carry entry ids.** The unusual and recurring checks pass the ids of the rows
  they found. What they find, and how, did not change. `INSIGHTS_VERSION` went up to 8,
  so each account's cached insights are worked out again once.
- **Charts are HTML.** Bars drawn by the server replaced Plotly, which removed about
  1 MB of script and the one exception in the Content-Security-Policy for its styles.
  `style-src-attr 'unsafe-inline'` stays, because bar heights come from the figures.
- **One typeface.** Anek Latin replaced Newsreader and IBM Plex Sans.
- **Pages stack at 1180 px.** Half of a narrower screen is too tight for five columns
  with amounts in crores.
- **Tests on pull requests only.** The workflow has read access to the code and no
  secrets.
