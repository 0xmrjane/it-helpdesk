# IT Helpdesk for Odoo 18 Community

## Overview / ภาพรวม

**IT Helpdesk for Odoo 18 Community** (`it_helpdesk`) routes employee IT requests through department approval, IT triage, assignment, and resolution. The companion addon **IT Helpdesk Asset** (`it_helpdesk_asset`) links each request to an assigned device so IT can see its holder, serial, warranty, and permitted repair history. The modules enforce role and company access on the server. Helpdesk depends on Odoo `base`, `hr`, and `mail`; Asset depends on Helpdesk. Companion Odoo development tooling: [odoo-dev-mcp](https://github.com/Mrjane888/odoo-dev-mcp).

> โมดูล **IT Helpdesk for Odoo 18 Community** (`it_helpdesk`) จัดการคำขอ IT ตั้งแต่พนักงานส่งคำขอ หัวหน้าฝ่ายอนุมัติ ทีม IT รับงาน จนบันทึกผลและปิดเคส โมดูลเสริม **IT Helpdesk Asset** (`it_helpdesk_asset`) ผูกเคสกับเครื่องที่พนักงานถือครอง เพื่อให้ IT ดูผู้ถือครอง serial วันหมดประกัน และประวัติซ่อมที่ตนมีสิทธิ์อ่านได้ กฎสิทธิ์ตรวจทั้งบทบาทและบริษัทฝั่งเซิร์ฟเวอร์ Helpdesk ใช้ `base`, `hr`, `mail` และ Asset ขึ้นกับ Helpdesk โปรเจกต์เครื่องมือพัฒนา Odoo ที่ใช้คู่กัน: [odoo-dev-mcp](https://github.com/Mrjane888/odoo-dev-mcp)

## Workflow / ขั้นตอนการทำงาน

Tickets move through nine states in code: `draft`, `pending_approval`, `returned`, `queued`, `assigned`, `in_progress`, `closed`, `rejected`, and `cancelled`. Case numbers (`HD-00001` style, via `ir.sequence`) are assigned when the draft is created, and mail activities notify approvers, IT managers, and assignees at each handoff. A requester can withdraw (cancel) a request only before it enters the IT queue, and company-transfer cancellation is available only in `draft`, `pending_approval`, or `returned`.

> เคสในระบบมี 9 สถานะ ได้แก่ `draft`, `pending_approval`, `returned`, `queued`, `assigned`, `in_progress`, `closed`, `rejected` และ `cancelled` ระบบออกเลขเคส (`HD-00001` ผ่าน `ir.sequence`) ตั้งแต่สร้างฉบับร่าง และสร้างกิจกรรมแจ้งเตือนหัวหน้าฝ่าย หัวหน้าทีม IT และผู้รับงานในแต่ละขั้น ผู้แจ้งยกเลิกคำขอเองได้เฉพาะก่อนเข้าคิว IT และการยกเลิกเพราะย้ายบริษัททำได้เฉพาะสถานะ `draft`, `pending_approval` หรือ `returned`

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

1. **Submit:** The employee creates a draft in **My Requests** and clicks **Submit**.
2. **Approve:** The department manager opens **Department Approvals** to approve, return with a reason (editable and resubmittable), or reject.
3. **Triage & Assign:** The IT manager opens **IT Queue**, sets priority, and assigns (or reassigns) an IT staff member.
4. **Resolve:** The assignee opens **My IT Work**, starts work, and closes the ticket with a resolution note.

> 1. **ส่งคำขอ:** พนักงานสร้างฉบับร่างใน **My Requests** แล้วกด **Submit**
> 2. **อนุมัติ:** หัวหน้าฝ่ายเปิด **Department Approvals** เพื่ออนุมัติ ส่งกลับพร้อมเหตุผล (แก้ไขแล้วส่งใหม่ได้) หรือปฏิเสธ
> 3. **จัดลำดับและมอบหมาย:** หัวหน้าทีม IT เปิด **IT Queue** กำหนดความสำคัญ และมอบหมายหรือเปลี่ยนผู้รับงาน
> 4. **ดำเนินงานและปิดเคส:** เจ้าหน้าที่เปิด **My IT Work** กดเริ่มงาน แล้วบันทึกผลการแก้ไขก่อนปิดเคส

## Security & Multi-Company / สิทธิ์การใช้งานและหลายบริษัท

- **Five independent security groups** (assignable in **Settings → Users**); a user may hold multiple roles, with record rules combining while the global company rule always applies.
- **Role-scoped record rules & server-side guards:** requesters see only their own tickets, approvers see tickets routed to them (excluding drafts), IT staff see assigned work, IT managers see the IT queue, and a global rule restricts every ticket to the user's enabled companies. Every workflow action re-checks permissions, state, and company on the server—not only in UI visibility.
- **Multi-company & HR prerequisites:** tickets belong to the requester's active `hr.employee` company. Before submitting, the employee must belong to a department whose manager is linked to an active user with access to that company and the **Helpdesk Department Manager** role. IT assignees must hold **Helpdesk IT Staff** and have access to the ticket company. A stored computed flag (`employee_company_mismatch`) tracks tickets whose employee later moves to another company.
- **No shipped credentials:** demo users have no preset passwords, and `docker-compose.yml` requires `ODOO_DB_PASSWORD` to be set.

> - **กลุ่มสิทธิ์อิสระ 5 บทบาท** (กำหนดใน **Settings → Users**) หนึ่งคนถือหลายบทบาทได้ โดยกฎการมองเห็นจะรวมสิทธิ์ตามบทบาทและยังอยู่ภายใต้กฎบริษัทเสมอ
> - **กฎการมองเห็นและตรวจสอบฝั่งเซิร์ฟเวอร์:** ผู้แจ้งเห็นเฉพาะเคสของตน หัวหน้าฝ่ายเห็นเคสที่ส่งมาอนุมัติ (ไม่เห็นฉบับร่าง) เจ้าหน้าที่ IT เห็นงานที่ได้รับมอบหมาย หัวหน้าทีม IT เห็นคิว IT และกฎระดับระบบจำกัดให้เห็นเฉพาะเคสในบริษัทที่ผู้ใช้มีสิทธิ์ ทุกการเปลี่ยนสถานะตรวจสอบสิทธิ์ สถานะ และบริษัทซ้ำบนเซิร์ฟเวอร์ ไม่ใช่แค่ซ่อนปุ่มบนหน้าจอ
> - **เงื่อนไขหลายบริษัทและข้อมูลพนักงาน:** เคสผูกกับบริษัทของ `hr.employee` ที่ยังใช้งานอยู่ ผู้แจ้งต้องมีฝ่ายที่มีหัวหน้าฝ่ายผูกกับบัญชีที่ใช้งานอยู่ มีสิทธิ์เข้าบริษัทของเคส และมีบทบาท **Helpdesk Department Manager** ส่วนผู้รับงาน IT ต้องมีบทบาท **Helpdesk IT Staff** และเข้าบริษัทของเคสได้ ระบบมีฟิลด์คำนวณแบบเก็บค่า (`employee_company_mismatch`) สำหรับตรวจจับเคสที่พนักงานย้ายบริษัทในภายหลัง
> - **ไม่มีการฝังรหัสผ่าน:** บัญชีตัวอย่างไม่มีรหัสผ่านที่แจกไว้ และ `docker-compose.yml` บังคับให้ตั้งค่า `ODOO_DB_PASSWORD` ก่อนเริ่มบริการ

| Role / บทบาท | Menu / เมนู | Responsibility / หน้าที่ |
| --- | --- | --- |
| Helpdesk Employee | My Requests | Create, submit, revise returned requests, or withdraw before IT queueing / สร้าง ส่ง แก้ไขคำขอที่ถูกส่งกลับ และยกเลิกก่อนเข้าคิว IT |
| Helpdesk Department Manager | Department Approvals | Approve, return with a reason, or reject department requests / อนุมัติ ส่งกลับพร้อมเหตุผล หรือปฏิเสธคำขอของฝ่าย |
| Helpdesk IT Manager | IT Queue, Categories | Set priority, assign/reassign IT staff, and manage categories / กำหนดความสำคัญ มอบหมาย/เปลี่ยนผู้รับงาน และจัดการหมวดหมู่ |
| Helpdesk IT Staff | My IT Work | Start assigned work and close with a resolution note / เริ่มทำงานและปิดเคสพร้อมผลการแก้ไข |
| Helpdesk Transfer Administrator | Company Transfers | Cancel eligible pre-queue requests after an employee moves company / ยกเลิกคำขอที่เข้าเงื่อนไขเมื่อพนักงานย้ายบริษัท |

## Quick Start & Demo / การติดตั้งและข้อมูลทดสอบ

### Existing Odoo 18 / ติดตั้งบน Odoo 18 ที่มีอยู่แล้ว

1. Verify Odoo is version **18.0** and back up the target database first.
2. Copy both `it_helpdesk` and `it_helpdesk_asset` folders into a directory listed in Odoo's `addons_path` (or add the repository root and restart the Odoo service).
3. Sign in as administrator, enable **Developer Mode**, and run **Apps → Update Apps List**.
4. Search for **IT Helpdesk** and click **Activate**, then activate **IT Helpdesk Asset**.
5. Assign roles in **Settings → Users** and verify employee/department manager records.

No manual PostgreSQL changes are required; Odoo manages schema updates and dependencies (`base`, `hr`, `mail`) during activation.

> 1. ตรวจว่า Odoo เป็นเวอร์ชัน **18.0** และสำรองฐานข้อมูลที่จะติดตั้งก่อน
> 2. นำทั้งโฟลเดอร์ `it_helpdesk` และ `it_helpdesk_asset` ไปไว้ในตำแหน่งที่อยู่ใน `addons_path` ของ Odoo (หรือเพิ่ม root ของ repo แล้วรีสตาร์ตบริการ Odoo)
> 3. เข้าระบบด้วยบัญชีผู้ดูแล เปิด **Developer Mode** แล้วไปที่ **Apps → Update Apps List**
> 4. ค้นหา **IT Helpdesk** แล้วกด **Activate** จากนั้นติดตั้ง **IT Helpdesk Asset**
> 5. ไปที่ **Settings → Users** เพื่อกำหนดบทบาทและตรวจข้อมูลพนักงาน/หัวหน้าฝ่าย
>
> ไม่ต้องแก้ PostgreSQL หรือสร้างตารางเอง Odoo จะปรับโครงสร้างฐานข้อมูลและจัดการโมดูล dependency (`base`, `hr`, `mail`) ให้ระหว่างติดตั้ง

### Docker Compose / ติดตั้งด้วย Docker Compose

On a machine with Docker Compose and virtualization enabled, set a database password and start the stack (both `./it_helpdesk` and `./it_helpdesk_asset` are mounted automatically):

> บนเครื่องที่รัน Docker Compose และเปิด virtualization แล้ว ให้ตั้งรหัสผ่านฐานข้อมูลและเริ่มบริการ (ระบบ mount ทั้ง `./it_helpdesk` และ `./it_helpdesk_asset` ให้อัตโนมัติ):

```powershell
$env:ODOO_DB_PASSWORD = 'choose-a-strong-local-password'
docker compose up -d
```

Open <http://127.0.0.1:8069/web/database/manager>, create a database (check **Load demonstration data** only if you want sample records), sign in as administrator, and activate **IT Helpdesk** followed by **IT Helpdesk Asset** in **Apps**. For a persistent local password, create an untracked `.env` file with `ODOO_DB_PASSWORD=<your password>` (do not commit it). Stop the services with `docker compose down`; database and filestore data remain in named volumes.

*Environment note:* The current native Odoo 18 clean-checkout test is documented below. `docker compose config` was validated, but Docker Desktop's Linux engine did not start in this environment, so the Compose stack was not executed here.

> เปิด <http://127.0.0.1:8069/web/database/manager> สร้างฐานข้อมูล (เลือก **Load demonstration data** เฉพาะเมื่อต้องการข้อมูลตัวอย่าง) เข้าระบบผู้ดูแล แล้วติดตั้ง **IT Helpdesk** ตามด้วย **IT Helpdesk Asset** ในหน้า **Apps** หากต้องการเก็บรหัสผ่านในเครื่อง ให้สร้างไฟล์ `.env` ที่ไม่ถูก commit พร้อมค่า `ODOO_DB_PASSWORD=<รหัสผ่าน>` หยุดบริการด้วย `docker compose down` โดยข้อมูลฐานข้อมูลและ filestore ยังอยู่ใน Docker volumes
>
> *หมายเหตุสภาพแวดล้อมพัฒนา:* ผลทดสอบ clean checkout ด้วย Odoo 18 แบบ native อยู่ด้านล่าง `docker compose config` ผ่าน แต่ Docker Desktop Linux engine ใช้งานไม่ได้ในสภาพแวดล้อมนี้ จึงยังไม่ได้รัน Compose stack

### Demonstration Data / ข้อมูลตัวอย่าง

Enabling demo data on a disposable database loads six accounts (`helpdesk.demo.requester`, `helpdesk.demo.manager`, `helpdesk.demo.staff`, `helpdesk.demo.it.manager`, `helpdesk.demo.transfer`, and `helpdesk.demo.multi`, which combines employee and department manager roles), ten `HD-DEMO-*` tickets covering every workflow state plus an active company-transfer mismatch, a department, linked employees, a second company, and two categories. Set passwords in **Settings → Users** before signing in; no demo passwords are distributed. Do not load demo data in production databases.

> เมื่อเปิด demo data บนฐานข้อมูลทดสอบ ระบบจะเพิ่มบัญชีตัวอย่าง 6 บัญชี (`helpdesk.demo.requester`, `helpdesk.demo.manager`, `helpdesk.demo.staff`, `helpdesk.demo.it.manager`, `helpdesk.demo.transfer` และ `helpdesk.demo.multi` ที่รวมบทบาทพนักงานและหัวหน้าฝ่าย) เคส `HD-DEMO-*` 10 ใบครอบคลุมทุกสถานะรวมเคสย้ายบริษัท พร้อมข้อมูลฝ่าย พนักงาน บริษัทที่สอง และ 2 หมวดหมู่ ต้องตั้งรหัสผ่านใน **Settings → Users** ก่อนใช้งาน (ไม่มีรหัสผ่านที่แจกไว้) และไม่ควรโหลด demo data ในฐานข้อมูลใช้งานจริง

### Equipment history walkthrough / สาธิตประวัติอุปกรณ์

Install **IT Helpdesk Asset** after **IT Helpdesk** on a disposable database with demo data enabled. The asset addon adds an **Equipment** menu for employees and IT roles. An employee sees equipment currently assigned to them; IT staff can read equipment in enabled companies; IT managers can maintain the registry. Open a device to see its serial number, holder, warranty date, and the count of tickets visible to you. **View tickets** opens the ticket list with status and resolution filtered to that device; Odoo still applies the ticket ACL and record rules.

The demo device **Demo Operations Laptop** (`DEMO-LT-001`, warranty through 2027-01-15) has a closed case with the resolution “Reseated the memory module and verified three successful starts,” an in-progress case, and a new case awaiting approval. Set passwords for the demo users in **Settings → Users**; none are shipped. To demonstrate a fresh request, sign in as `helpdesk.demo.requester`, open **My Requests**, create a ticket and select that laptop, then **Submit**. Sign in as `helpdesk.demo.manager` to **Approve**, `helpdesk.demo.it.manager` to set priority and **Assign**, and `helpdesk.demo.staff` to **Start work** and **Close** with a resolution note. Return to **Equipment → Demo Operations Laptop** to inspect the new case alongside the earlier repair.

> ติดตั้ง **IT Helpdesk Asset** ต่อจาก **IT Helpdesk** บนฐานทดสอบที่เปิดข้อมูลเดโม เมนู **Equipment** แสดงทะเบียนตามสิทธิ์: พนักงานเห็นเครื่องที่ตนถือครอง ทีม IT อ่านเครื่องในบริษัทที่เปิดใช้งาน และผู้จัดการ IT ดูแลทะเบียนได้ หน้าเครื่องแสดง serial ผู้ถือครอง วันหมดประกัน และจำนวนเคสที่ตนมองเห็น ปุ่ม **View tickets** เปิดรายการ ticket ของเครื่องพร้อมสถานะและผลการแก้ไข โดยยังใช้ ACL และ record rules ของ Ticket
>
> เครื่องตัวอย่าง **Demo Operations Laptop** (`DEMO-LT-001` หมดประกัน 2027-01-15) มีเคสที่ซ่อมเสร็จแล้ว เคสกำลังทำ และเคสรออนุมัติ ตั้งรหัสผ่านให้บัญชีเดโมใน **Settings → Users** ก่อนสาธิต: ผู้แจ้ง `helpdesk.demo.requester` สร้างเคสและเลือกเครื่อง → หัวหน้า `helpdesk.demo.manager` อนุมัติ → ผู้จัดการ IT `helpdesk.demo.it.manager` มอบหมาย → เจ้าหน้าที่ `helpdesk.demo.staff` เริ่มงานและปิดพร้อมผลการแก้ไข → กลับมาดูประวัติบนหน้าเครื่อง

### Module structure / โครงสร้างโมดูล

```mermaid
flowchart LR
    H[it_helpdesk<br/>ticket workflow and ticket rules] --> A[it_helpdesk_asset<br/>equipment registry and asset_id]
    A --> R[Equipment history action]
    R --> T[Ticket search under the viewer's ACL and record rules]
```

> `it_helpdesk_asset` ขยาย Ticket ผ่านจุดขยายฟิลด์ที่อนุญาตของ `it_helpdesk` และหน้า History ค้นหา Ticket ด้วยสิทธิ์ของผู้ใช้ที่เปิดหน้า ไม่ใช้ `sudo()` อ่านประวัติ

The equipment dropdown helps requesters find their own device, while create/write validation independently checks the current holder, company, and editable ticket state for direct RPC calls. The history action searches tickets as the viewer; its visible count is computed in that user's company context. A directly embedded One2many list was removed because it exposed hidden ticket IDs during testing. This keeps the asset page from bypassing the existing ticket rules.

> รายการเลือกเครื่องช่วยให้หาเครื่องของตนง่าย แต่การสร้าง/แก้ Ticket ตรวจผู้ถือครอง บริษัท และสถานะอีกครั้งที่ ORM แม้เรียก RPC ตรง หน้า History ค้นหา Ticket ด้วยสิทธิ์ผู้ใช้จริงและนับเฉพาะเคสที่มองเห็นได้ตามบริษัทที่เปิดใช้งาน ระหว่างทดสอบพบว่าการฝัง One2many เปิดเผย ID ของเคสที่ถูกซ่อน จึงเปลี่ยนเป็นปุ่มเปิดรายการที่ผ่านกฎ Ticket เดิม

## Screenshots / ภาพหน้าจอ

Captured from an isolated Odoo 18 test database using role-specific accounts.

> ภาพหน้าจอจริงจากฐานข้อมูลทดสอบ Odoo 18 แบบแยก ด้วยบัญชีตามบทบาทต่าง ๆ

![Employee request form](docs/images/request-form.png)

![IT manager queue](docs/images/it-queue.png)

![IT staff work list](docs/images/my-it-work.png)

The following screenshots were captured on a disposable native Odoo 18 database during a four-role web walkthrough. The requester selected `DEMO-LT-001`, the department manager approved, the IT manager assigned the ticket, and IT staff closed it with a resolution note. The IT manager's history view shows the new closed ticket beside the earlier repair, while a pending approval ticket remains hidden by the ticket rule.

> ภาพต่อไปนี้มาจากการเดิน Web Client จริงบนฐานทดสอบ Odoo 18: ผู้แจ้งเลือกเครื่อง หัวหน้าอนุมัติ ผู้จัดการ IT มอบหมาย และเจ้าหน้าที่ปิดเคสพร้อมผลการแก้ไข หน้า History ของผู้จัดการ IT เห็นเคสใหม่และเคสซ่อมก่อนหน้า โดยเคสรออนุมัติยังถูกซ่อนตามสิทธิ์ Ticket

![Requester selects a laptop on a new ticket](docs/images/ticket-equipment-selection.png)

![IT manager sees the equipment holder, serial and warranty](docs/images/equipment-form.png)

![IT manager sees permitted repair history and resolution notes](docs/images/equipment-history.png)

## Testing / การทดสอบ

- **Automated suite:** `it_helpdesk/tests` covers workflow, security, extension hooks, and HTTP access; `it_helpdesk_asset/tests` covers registry rules, ticket linking, and history access.
- **RPC security test:** `test_ticket_access_http.py` authenticates as a user who can open Helpdesk but cannot read another user's request, posts to `/web/dataset/call_kw/it.helpdesk.ticket/web_read` (the JSON-RPC endpoint used by the web client), and asserts that no ticket fields leak and that a hidden ticket produces the same denial as a missing ID.
- **Web client walkthrough:** after setting demo passwords, sign in as each demo account to verify role-scoped menus (**My Requests**, **Department Approvals**, **IT Queue**, **My IT Work**, **Company Transfers**, **Equipment**) and walk a device-linked ticket from draft through submit, approve, assign, start, and close.

> - **ชุดทดสอบอัตโนมัติ:** `it_helpdesk/tests` ตรวจ workflow สิทธิ์ จุดขยาย และ HTTP ส่วน `it_helpdesk_asset/tests` ตรวจทะเบียน การผูกเครื่องกับ ticket และสิทธิ์ดูประวัติ
> - **การทดสอบความปลอดภัยผ่าน RPC:** `test_ticket_access_http.py` ล็อกอินด้วยบัญชีที่เข้า Helpdesk ได้แต่ไม่มีสิทธิ์อ่านเคสของผู้อื่น ยิงคำขอไปที่ `/web/dataset/call_kw/it.helpdesk.ticket/web_read` (endpoint เดียวกับ web client) แล้วตรวจว่าไม่มีข้อมูลเคสรั่วไหล และการปฏิเสธสิทธิ์ของเคสที่ถูกซ่อนเหมือนกับกรณี ID ที่ไม่มีอยู่จริง
> - **การทดสอบบน Web Client:** หลังตั้งรหัสผ่านบัญชีตัวอย่าง ให้สลับล็อกอินแต่ละบัญชีเพื่อตรวจเมนูตามบทบาท (**My Requests**, **Department Approvals**, **IT Queue**, **My IT Work**, **Company Transfers**, **Equipment**) และทดลองเดินเคสที่ผูกอุปกรณ์ตั้งแต่สร้าง ส่ง อนุมัติ มอบหมาย เริ่มงาน จนปิดเคส

Run the automated suite against a separate test database (replace `-i` with `-u` on an existing test database):

> รันชุดทดสอบอัตโนมัติบนฐานข้อมูลทดสอบแยก (เปลี่ยน `-i` เป็น `-u` หากติดตั้งโมดูลไว้แล้วในฐานข้อมูลทดสอบ):

```text
python path/to/odoo/odoo-bin --addons-path=path/to/odoo/addons,path/to/it-helpdesk -d <new_test_database> -i it_helpdesk,it_helpdesk_asset --test-enable --test-tags=/it_helpdesk,/it_helpdesk_asset --stop-after-init
```

For an external PostgreSQL service, also pass `--db_host`, `--db_port`, `--db_user`, and `--db_password` as appropriate. On 2026-12-11, a clean checkout of commit `1f12e90` was installed with demo data on a newly created isolated PostgreSQL database under native Odoo 18: **52 tests, 0 failed, 0 errors** (`it_helpdesk` 26, `it_helpdesk_asset` 26). Both modules reached `installed`. The four-role Web Client walkthrough was completed on a disposable database: the linked ticket moved through `draft → pending_approval → queued → assigned → in_progress → closed`, and the final resolution appeared in the device history. Docker Compose syntax was checked; the Docker engine was unavailable here.

> หาก PostgreSQL อยู่แยกจาก Odoo ให้เพิ่ม `--db_host`, `--db_port`, `--db_user` และ `--db_password` ตามระบบ วันที่ 2026-12-11 ติดตั้ง clean checkout ของ commit `1f12e90` พร้อมข้อมูลเดโมบนฐาน PostgreSQL ใหม่ที่แยกไว้ด้วย Odoo 18 แบบ native: **52 เทส, 0 failed, 0 errors** (`it_helpdesk` 26, `it_helpdesk_asset` 26) สองโมดูลเป็น `installed` และเดิน Web Client ครบสี่บทบาทจาก `draft → pending_approval → queued → assigned → in_progress → closed` โดยผลซ่อมปรากฏในประวัติเครื่อง ตรวจไวยากรณ์ Docker Compose แล้ว แต่ engine ใช้งานไม่ได้ในเครื่องนี้

## Known Limitations / ข้อจำกัดปัจจุบัน

1. A closed case cannot be reopened. Create a new ticket and reference the previous case number if the issue returns.
2. A requester cannot cancel a case once it enters the IT queue. IT must continue the workflow and close it with a resolution note, even if the issue resolved itself.
3. Company-transfer cancellation is available only before approval (`draft`, `pending_approval`, or `returned`). If an employee transfers after the ticket enters the IT queue, the original company's IT team must complete and close it.
4. A department manager who is also the requester can approve their own ticket when HR routing assigns them as approver; the MVP does not auto-escalate to a higher manager.

> 1. เคสที่ปิดแล้วเปิดซ้ำไม่ได้ หากปัญหาเดิมกลับมาให้สร้างเคสใหม่และอ้างเลขเคสเดิมในรายละเอียด
> 2. เมื่อเคสเข้าคิว IT แล้ว ผู้แจ้งยกเลิกเองไม่ได้ ทีม IT ต้องดำเนินงานจนปิดเคสพร้อมบันทึกผล แม้ปัญหาจะหายเอง
> 3. การยกเลิกเพราะพนักงานย้ายบริษัททำได้เฉพาะก่อนอนุมัติ (`draft`, `pending_approval`, `returned`) ถ้าย้ายหลังเคสเข้าคิว IT แล้ว ทีม IT ของบริษัทเดิมต้องปิดงานตามขั้นตอน
> 4. หากหัวหน้าฝ่ายเป็นผู้แจ้งและระบบกำหนดให้อนุมัติเคสของตนเอง หัวหน้าฝ่ายสามารถอนุมัติได้ เวอร์ชันนี้ยังไม่ส่งต่อให้หัวหน้าระดับสูงกว่าอัตโนมัติ

## License / สัญญาอนุญาต

Licensed under the [GNU Lesser General Public License v3.0 (LGPL-3.0)](LICENSE), matching `'license': 'LGPL-3'` in `it_helpdesk/__manifest__.py`.

> เผยแพร่ภายใต้สัญญาอนุญาต [GNU Lesser General Public License v3.0 (LGPL-3.0)](LICENSE) ตรงกับค่า `'license': 'LGPL-3'` ในไฟล์ `it_helpdesk/__manifest__.py`
