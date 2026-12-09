# IT Helpdesk for Odoo 18 Community

[ภาษาไทย](#ภาษาไทย) · [English](#english)

## Overview

**IT Helpdesk for Odoo 18 Community** (`it_helpdesk`) is an addon that routes employee IT requests through department approval, IT triage, assignment and resolution, with company-transfer handling and per-role, per-company access control. It depends on `base`, `hr` and `mail`. The full Thai guide follows below; a detailed English guide starts at [English](#english). A companion project for Odoo development tooling: [odoo-dev-mcp](https://github.com/Mrjane888/odoo-dev-mcp).

### Workflow

```mermaid
flowchart LR
    D[Draft] -->|Submit| P[Pending approval]
    P -->|Approve| Q[IT queue]
    P -->|Return with reason| R[Returned]
    R -->|Edit and resubmit| P
    P -->|Reject with reason| X[Rejected]
    D -->|Withdraw| C[Cancelled]
    P -->|Withdraw| C
    R -->|Withdraw| C
    D -.->|Employee moved company: Transfer Administrator cancels| C
    P -.->|Same| C
    R -.->|Same| C
    Q -->|IT manager sets priority and assigns| A[Assigned]
    A -->|Reassign| A
    A -->|Start work| I[In progress]
    I -->|Close with resolution note| Z[Closed]
```

States in code: `draft`, `pending_approval`, `returned`, `queued`, `assigned`, `in_progress`, `closed`, `rejected`, `cancelled`. A requester can cancel (withdraw) only before the ticket enters the IT queue; company-transfer cancellation is available only in draft, pending approval or returned.

### Security and multi-company highlights

- Five independent groups: Employee, Department Manager, IT Staff, IT Manager, Transfer Administrator. Roles combine on one user.
- Record rules per role: requesters see their own tickets, approvers see tickets routed to them (not drafts), IT staff see their assigned work, IT managers see the IT queue, and a global rule limits every ticket to the user's enabled companies.
- Workflow actions re-check permissions, state and company on the server; they are not only hidden in the UI.
- Tickets belong to the requester's employee company; the approver and IT assignee must have access to that company. A stored computed flag marks tickets whose employee has since moved to another company.
- Case numbers (`HD-00001` style) come from an `ir.sequence`, assigned when the draft is created.
- No credentials are shipped: demo users have no password, and the Compose file requires `ODOO_DB_PASSWORD` to be set.

### Quick install with demo data

```powershell
$env:ODOO_DB_PASSWORD = 'choose-a-strong-local-password'
docker compose up -d
```

Open <http://127.0.0.1:8069/web/database/manager>, create a database with **Load demonstration data**, then activate **IT Helpdesk** in **Apps**. Demo data adds six users (`helpdesk.demo.*`) and ten `HD-DEMO-*` tickets covering every state; set their passwords in **Settings → Users**. For an existing Odoo 18, copy `it_helpdesk` into your `addons_path` instead. Use demo data on disposable databases only.

### Testing guide: RPC and web client

- **Automated:** `odoo -d <test_database> -i it_helpdesk --test-enable --test-tags /it_helpdesk --stop-after-init` (tests in workflow, security and HTTP access files).
- **RPC:** `test_ticket_access_http.py` authenticates as a user who can open Helpdesk but cannot read another user's request, posts to `/web/dataset/call_kw/it.helpdesk.ticket/web_read` (the call the web client makes), and asserts the ticket subject is not leaked and that a hidden ticket gives the same denial as a missing ID.
- **Web client:** after setting demo passwords, sign in as each demo user and compare menus: My Requests, Department Approvals, IT Queue, My IT Work, Company Transfers. Walk one ticket through submit, approve, assign, start and close.

## ภาษาไทย

โมดูลนี้เพิ่มระบบแจ้งปัญหา IT ให้ Odoo 18 Community ตั้งแต่พนักงานส่งคำขอ หัวหน้าฝ่ายอนุมัติ หัวหน้าทีม IT จัดลำดับและมอบหมายงาน จนเจ้าหน้าที่บันทึกผลและปิดเคส รวมถึงจัดการคำขอเมื่อพนักงานย้ายบริษัท

### ติดตั้งบน Odoo 18 ที่มีอยู่แล้ว

1. ตรวจว่า Odoo เป็นเวอร์ชัน **18.0** และสำรองฐานข้อมูลที่จะติดตั้งก่อน
2. นำโฟลเดอร์ `it_helpdesk` จาก repo นี้ไปไว้ในโฟลเดอร์ที่ Odoo อ่านจาก `addons_path` หากใช้โฟลเดอร์ใหม่ ให้เพิ่มตำแหน่งนั้นในค่า `addons_path` ของ Odoo แล้วรีสตาร์ตบริการ Odoo
3. เข้าระบบด้วยบัญชีผู้ดูแล เปิด **Developer Mode** แล้วไปที่ **Apps → Update Apps List**
4. ค้นหา **IT Helpdesk** แล้วกด **Activate** ในฐานข้อมูลที่ต้องการใช้งาน
5. ไปที่ **Settings → Users** เพื่อกำหนดบทบาทให้ผู้ใช้ และตรวจข้อมูลพนักงาน/หัวหน้าฝ่ายตามหัวข้อถัดไป

**ไม่ต้องแก้ PostgreSQL หรือสร้างตารางเอง** Odoo จะติดตั้งโมดูลและปรับฐานข้อมูลที่เลือกให้ แต่การติดตั้งมีการเปลี่ยนแปลงฐานข้อมูลจริง จึงควรสำรองไว้ก่อน โมดูลต้องใช้ `base`, `hr` และ `mail`; Odoo จัดการโมดูลที่เป็น dependency ระหว่างติดตั้ง

### หากยังไม่มี Odoo ในเครื่อง

ใช้ `docker-compose.yml` ใน repo นี้บนเครื่องที่รัน Docker Compose ได้ ตั้งรหัสผ่านฐานข้อมูลแล้วเริ่มบริการ:

```powershell
$env:ODOO_DB_PASSWORD = 'ตั้งรหัสผ่านที่รัดกุม'
docker compose up -d
```

เปิด <http://127.0.0.1:8069/web/database/manager> เพื่อสร้างฐานข้อมูล จากนั้นติดตั้ง **IT Helpdesk** ผ่านหน้า Apps ตามขั้นตอนด้านบน ถ้าต้องการบัญชีและเคสตัวอย่าง ให้เลือก **Load demonstration data** ตอนสร้างฐานข้อมูล หยุดบริการด้วย `docker compose down` โดยข้อมูลยังอยู่ใน Docker volumes

เครื่องที่ใช้พัฒนาโปรเจกต์นี้ยังรัน Docker ไม่ได้เพราะ virtualization ไม่พร้อม แต่ได้ติดตั้งบน Odoo 18 และ PostgreSQL แบบ native บนฐานข้อมูลใหม่แล้ว และชุดทดสอบผ่าน 18 เคส

### บทบาทและข้อมูลที่ต้องเตรียม

| บทบาทใน Odoo | เมนู | หน้าที่ |
| --- | --- | --- |
| Helpdesk Employee | My Requests | สร้าง ส่ง แก้ไขคำขอที่ถูกส่งกลับ และยกเลิกก่อนเข้าคิว IT |
| Helpdesk Department Manager | Department Approvals | อนุมัติ ส่งกลับพร้อมเหตุผล หรือปฏิเสธคำขอ |
| Helpdesk IT Manager | IT Queue, Categories | กำหนดความสำคัญ มอบหมาย/เปลี่ยนผู้รับงาน และจัดการหมวดหมู่ |
| Helpdesk IT Staff | My IT Work | เริ่มทำงานและปิดเคสพร้อมผลการแก้ไข |
| Helpdesk Transfer Administrator | Company Transfers | ยกเลิกคำขอที่เข้าเงื่อนไขเมื่อพนักงานย้ายบริษัท |

ผู้แจ้งต้องมีข้อมูลพนักงาน (`hr.employee`) ที่ยังใช้งานอยู่ ผูกกับบัญชีผู้ใช้และบริษัทปัจจุบัน พนักงานต้องมีฝ่าย และหัวหน้าฝ่ายต้องผูกกับบัญชีผู้ใช้ที่ยังใช้งานอยู่ มีสิทธิ์เข้าบริษัทของเคส และได้รับบทบาท **Helpdesk Department Manager** ผู้รับงาน IT ต้องมีบทบาท **Helpdesk IT Staff** และเข้าบริษัทของเคสได้ หนึ่งคนถือหลายบทบาทได้ แต่ยังอยู่ภายใต้กฎสิทธิ์ของบริษัท

### วิธีใช้งาน

1. พนักงานสร้างคำขอใน **My Requests** แล้วกด **Submit** ระบบออกเลขเคสตั้งแต่สร้างฉบับร่าง
2. หัวหน้าฝ่ายเปิด **Department Approvals** เพื่ออนุมัติ ส่งกลับให้แก้ไข หรือปฏิเสธ หากส่งกลับ พนักงานแก้ไขแล้วส่งใหม่ได้
3. หัวหน้าทีม IT เปิด **IT Queue** เพื่อกำหนดความสำคัญและมอบหมายเจ้าหน้าที่
4. เจ้าหน้าที่เปิด **My IT Work** กดเริ่มงาน แล้วบันทึกผลการแก้ไขก่อนปิดเคส

ระบบสร้างกิจกรรมแจ้งผู้รับผิดชอบในแต่ละขั้น และจำกัดการมองเห็นเคสตามบทบาทและบริษัท [ดูภาพหน้าจอจริง](#screenshots)

### ข้อมูลตัวอย่างและการทดสอบ

ถ้าเปิด demo data ตอนสร้างฐานข้อมูล โมดูลจะเพิ่มบัญชีตัวอย่าง 6 บัญชี เคส `HD-DEMO-*` 10 ใบที่ครอบคลุมทุกสถานะ รวมเคสย้ายบริษัท และข้อมูลฝ่าย/พนักงานประกอบ บัญชีเหล่านี้ **ไม่มีรหัสผ่านที่แจกไว้** ผู้ดูแลต้องตั้งรหัสผ่านใน **Settings → Users** ก่อนใช้งาน ไม่ควรโหลด demo data ในฐานข้อมูลใช้งานจริง

มีชุดทดสอบ 3 ไฟล์: `test_ticket_workflow.py`, `test_ticket_security.py` และ `test_ticket_access_http.py` รันบนฐานข้อมูลทดสอบแยกด้วยคำสั่งใน [Automated tests](#automated-tests) โดยเปลี่ยน `<test_database>` เป็นชื่อฐานข้อมูลทดสอบ ผลตรวจล่าสุดจาก clean checkout คือ **18 tests ผ่าน ไม่มี failure/error**

### ข้อจำกัดปัจจุบัน

1. เคสที่ปิดแล้วเปิดซ้ำไม่ได้ ถ้าปัญหาเดิมกลับมาให้สร้างเคสใหม่และอ้างเลขเคสเดิมในรายละเอียด
2. เมื่อเคสเข้าคิว IT แล้ว ผู้แจ้งยกเลิกเองไม่ได้ ทีม IT ต้องดำเนินงานจนปิดเคส พร้อมบันทึกผล แม้ปัญหาจะหายเอง
3. การยกเลิกเพราะพนักงานย้ายบริษัททำได้เฉพาะสถานะ Draft, Pending approval และ Returned ถ้าย้ายหลังเคสเข้าคิว IT แล้ว ทีม IT ของบริษัทเดิมต้องปิดงานตามขั้นตอน
4. หากหัวหน้าฝ่ายเป็นผู้แจ้งและระบบกำหนดให้อนุมัติเคสของตนเอง หัวหน้าฝ่ายสามารถอนุมัติได้ เวอร์ชันนี้ยังไม่ส่งต่อให้หัวหน้าระดับสูงกว่าอัตโนมัติ

## English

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

## License

Licensed under the [GNU Lesser General Public License v3.0 (LGPL-3.0)](LICENSE), matching `'license': 'LGPL-3'` in `it_helpdesk/__manifest__.py`.
