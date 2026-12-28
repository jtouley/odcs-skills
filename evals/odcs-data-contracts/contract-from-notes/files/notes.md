# Notes from the call with Priya (reservations)

- room_nights has a row for every night of every booking. People keep counting rows and calling it bookings.
- net_amt is euros, without VAT. Revenue calls it "net room revenue".
- channel: WEB is our own site, OTA is booking.com and the like, TEL is the call centre.
- rate_plan: two-letter codes. Priya thinks there are about nine, she'll look for the list.
- cancelled_at is empty unless the booking was cancelled. Cancelled nights stay in the table.
- The load is usually done by 6 in the morning. She doesn't want to promise that yet.
- Rows are kept for 7 years, that one is a legal requirement and she's fine with it being in the contract.
- We have a dbt test, tests/no_double_booked_rooms.sql, that fails if a room is sold twice for a night.
- There should always be at least one row per load, an empty table means the load broke.
- guest_email is personal data. Our rules for it: https://intranet.example.com/policies/guest-data
- Questions go to #reservations-data on Slack, https://example.slack.com/archives/C0RESV
- Finance pays reservations 200 euros a month for this feed.
