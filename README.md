# Child-Bearu

Case records for a child care centre: registrations, assessments, case histories, counselling,
sessions, family meetings and official visits.

## Run it

Double-click `start.bat` (needs Python 3.10+), then open http://127.0.0.1:5055.
The first visit asks you to choose the admin password.

## How it works

- Flask, with records stored as JSON files. No database server.
- `data/sample/` holds invented starter records. On first run they are copied to `data/live/`,
  where all changes are saved. `data/live/` is never committed.
- To start with an empty casebook, delete the files in `data/sample/` before the first run.

## Who can do what

| | Staff | Admin |
|---|---|---|
| View children and add records | yes | yes |
| Edit, delete, PDF, CSV export | no | yes |
| Approve new accounts | no | yes |

It listens on this computer only. Before putting it on a network, add HTTPS and a production server.
