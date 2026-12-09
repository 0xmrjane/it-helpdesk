# IT Helpdesk for Odoo 18 Community

An employee IT request workflow with department approval, IT triage, assignment, resolution, and company transfer handling. The addon depends on Odoo `base`, `hr`, and `mail`.

## Install with Docker Compose

Use a clean checkout and a machine with Docker Compose and virtualization available. Set a database password before starting the services:

```powershell
$env:ODOO_DB_PASSWORD = 'choose-a-strong-local-password'
docker compose up -d
```

Open <http://127.0.0.1:8069/web/database/manager>, create a database, and select **Load demonstration data** only if you want the sample users and tickets. Sign in as the database administrator. In **Apps**, update the apps list if needed, search for **IT Helpdesk**, and click **Activate**. The addon is mounted from `./it_helpdesk` by `docker-compose.yml`.

For a persistent local password, create an untracked `.env` file with `ODOO_DB_PASSWORD=<your password>`. Do not commit it. Stop the services with `docker compose down`; the database and filestore remain in named volumes.

Docker execution was unavailable in the development environment because Windows virtualization was disabled. The addon was instead installed into a fresh PostgreSQL database using a native Odoo 18 source checkout; all 18 automated tests passed there. The Compose file itself was not run in that environment.

## Roles and workflow

Assign these independent security groups in **Settings → Users**. A user may hold more than one role; access rules combine the roles while the company rule still applies.

| Role | Menu | Responsibility |
| --- | --- | --- |
| Helpdesk Employee | My Requests | Create, submit, revise returned requests, or cancel before IT queueing |
| Helpdesk Department Manager | Department Approvals | Approve, return with a reason, or reject their department's requests |
| Helpdesk IT Manager | IT Queue, Categories | Set priority, assign and reassign IT staff, manage categories |
| Helpdesk IT Staff | My IT Work | Start assigned work and close with a resolution note |
| Helpdesk Transfer Administrator | Company Transfers | Cancel an eligible request after its employee moves company |

Before submitting a request, the requester needs an active `hr.employee` linked to their user in the current company. That employee needs a department whose manager is linked to an active user. The manager must have access to the ticket company and the Helpdesk Department Manager role. IT assignees need the Helpdesk IT Staff role and access to the ticket company.

1. The employee creates a draft in **My Requests** and selects **Submit**.
2. The department manager opens **Department Approvals** and approves, returns, or rejects it. A returned request can be edited and submitted again.
3. The IT manager opens **IT Queue**, sets priority, and assigns an IT staff member.
4. The assignee opens **My IT Work**, starts work, and closes the case with a resolution note.

The case number is assigned when the draft is created. Activities notify approvers, IT managers, and assignees as the case moves through the workflow. Record rules restrict each view to cases the role may see. The server also checks workflow permissions and state on every action.

## Demonstration data

When demo data is enabled on database creation, the addon loads six users with logins `helpdesk.demo.requester`, `helpdesk.demo.manager`, `helpdesk.demo.staff`, `helpdesk.demo.it.manager`, `helpdesk.demo.transfer`, and `helpdesk.demo.multi`. The final account combines employee and department manager roles. Set passwords through **Settings → Users** before signing in as these accounts; the addon does not distribute demo passwords.

Ten `HD-DEMO-*` records cover draft, pending approval, returned, IT queue, assigned, in progress, closed, rejected, cancelled, and an active company transfer mismatch. The sample includes a department, linked employees, a second company, and two categories. Demo records are intended for a disposable database.

## Screenshots

These screens were captured from an isolated Odoo 18 test database with role-specific accounts.

![Employee request form](docs/images/request-form.png)

![IT manager queue](docs/images/it-queue.png)

![IT staff work list](docs/images/my-it-work.png)

## Automated tests

The addon includes `test_ticket_workflow.py`, `test_ticket_security.py`, and `test_ticket_access_http.py`. The HTTP case authenticates as a user who can open Helpdesk but cannot read another request, calls the same `web_read` JSON-RPC endpoint as the web client, and checks that no ticket fields appear in the response. It also compares the denial from a hidden ticket with that from a missing ID.

To run the tests against an isolated Odoo 18 installation, add this repository to `--addons-path` and run:

```text
odoo -d <test_database> -i it_helpdesk --test-enable --test-tags /it_helpdesk --stop-after-init
```

On an existing test database, replace `-i` with `-u`. Keep test databases separate from business data.

## Known limitations

1. A closed case cannot be reopened. Create a new ticket and refer to the old case number in its description if the issue returns.
2. A requester cannot cancel a case once it enters the IT queue. IT must continue the workflow and close it with an appropriate resolution note, including when the issue has resolved itself.
3. Company transfer cancellation is available only before approval, in draft, pending approval, or returned states. If the employee moves company after the request enters the IT queue, the IT team in the original company must complete and close the case.
4. A department manager who is also the requester can approve their own ticket when HR routing assigns them as approver. The MVP does not escalate such requests to a higher manager.
