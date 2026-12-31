# Expense Tracker deployment

## 1. Check the old database before switching

Open the old database in Render and check its expiry date. If you need its users or expenses, recover an existing PostgreSQL dump first. Render disables access at expiry and gives you 14 days to upgrade before deleting the data. A paid upgrade during that window can restore access for export. If the database was deleted, recovery requires a previous export. A fresh database starts with empty tables. [Render database expiry](https://render.com/docs/free#30-day-limit)

## 2. Create the static site

Use the Git branch containing the frontend version you want to publish. Verify the backend address in the first rewrite matches the existing web service. If the backend already belongs to a Blueprint, update that same Blueprint with the revised root `render.yaml` and review the sync preview. For a manually created backend, use **New → Static Site** and connect the repository directly. Creating a second full Blueprint can provision a duplicate backend.

| Static site setting | Value |
| --- | --- |
| Root directory | `frontend` |
| Build command | `npm ci --include=dev && npm run build` |
| Publish directory | `dist` |

For manual setup, enter both rules in **Redirects/Rewrites**, in this order.

| Action | Source | Destination |
| --- | --- | --- |
| Rewrite | `/api/*` | `https://expense-tracker-6hip.onrender.com/api/*` |
| Rewrite | `/*` | `/index.html` |

The first rule keeps API requests on the frontend's browser origin for session cookies and CSRF. The second serves React routes such as `/login` on refresh. The static site needs no database credentials. Copy its actual HTTPS URL from Render. [Render rewrites](https://render.com/docs/redirects-rewrites)

## 3. Create a PostgreSQL host in Oracle Cloud

Use **Compute → Instances → Create instance** in your OCI home region. Select **Ubuntu 24.04**, an **Always Free eligible** shape such as Ampere A1 with 1 OCPU and 6 GB RAM, and an eligible boot volume within your remaining account allowance. Check the cost summary. Choose a public subnet with an internet gateway, assign a public IPv4 address and save your SSH private key. Use a stable public IP for the steps below. Oracle can reclaim idle free instances. Keep backups off the VM. [Oracle free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)

In Render open the **backend web service → Connect → Outbound** and copy every CIDR range shown. On the Oracle instance's subnet security list or attached network security group, allow stateful ingress TCP 5432 from each Render range. Restrict SSH (TCP 22) to your own public IP with a /32 suffix. Review existing security-list rules too, as allow rules across lists and groups are additive. [Render outbound addresses](https://render.com/docs/outbound-ip-addresses)

From PowerShell connect with `ssh -i "PATH_TO_PRIVATE_KEY" ubuntu@VM_PUBLIC_IP`. Run the remaining Linux commands on the VM. These steps assume a fresh Ubuntu instance dedicated to this database.

```bash
sudo apt update
sudo apt install -y postgresql postgresql-contrib iptables-persistent
sudo -u postgres createuser --pwprompt expense_app
sudo -u postgres createdb --owner=expense_app expense_tracker
```

Save the role password in your password manager. Use a long randomly generated alphanumeric password to simplify the connection URL. Set the two variables below to the actual Oracle public IP and all Render ranges separated by spaces. The example addresses are placeholders.

```bash
DB_IP=203.0.113.10
RENDER_RANGES="192.0.2.0/24 198.51.100.0/24"
PG_DIR=$(sudo -u postgres psql -Atc 'SHOW data_directory')
HBA=$(sudo -u postgres psql -Atc 'SHOW hba_file')

sudo openssl req -new -x509 -nodes -days 365 -newkey rsa:3072 \
  -keyout "$PG_DIR/render-db.key" -out "$PG_DIR/render-db.crt" \
  -subj "/CN=$DB_IP" -addext "subjectAltName=IP:$DB_IP"
sudo chown postgres:postgres "$PG_DIR/render-db.key" "$PG_DIR/render-db.crt"
sudo chmod 600 "$PG_DIR/render-db.key"
sudo -u postgres psql -c "ALTER SYSTEM SET ssl = on"
sudo -u postgres psql -c "ALTER SYSTEM SET ssl_cert_file = 'render-db.crt'"
sudo -u postgres psql -c "ALTER SYSTEM SET ssl_key_file = 'render-db.key'"
sudo -u postgres psql -c "ALTER SYSTEM SET listen_addresses = '*'"

for cidr in $RENDER_RANGES; do
  echo "hostssl expense_tracker expense_app $cidr scram-sha-256" | sudo tee -a "$HBA"
  sudo iptables -I INPUT 1 -p tcp -s "$cidr" --dport 5432 -j ACCEPT
done
sudo netfilter-persistent save
sudo systemctl restart postgresql
pg_lsclusters
sudo cat "$PG_DIR/render-db.crt"
```

The cluster should show **online**. Copy the public certificate including its BEGIN and END lines. Keep the private key on the VM. Schedule certificate renewal before the year ends and update Render's copy when rotating it. [PostgreSQL certificate verification](https://www.postgresql.org/docs/current/libpq-ssl.html)

## 4. Restore existing data if you have a dump

Restore into the empty Oracle database **before** pointing Flask at it. If the old source is accessible, pause writes and use a PostgreSQL client at least as recent as the source server to export. For example, run `pg_dump -Fc -h OLD_EXTERNAL_HOST -U OLD_USER -d OLD_DATABASE -W -f expenses.dump` over a verified TLS connection. Use a target PostgreSQL major version at least as new as the source for the restore. If your source requires a newer release than Ubuntu ships by default, install that release before restoring.

Transfer the custom-format dump to the VM over SSH. On the VM run the command below and enter the app role password. For a fresh start, skip this section.

```bash
pg_restore --exit-on-error --single-transaction --no-owner --no-acl \
  -h 127.0.0.1 -U expense_app -d expense_tracker expenses.dump
```

## 5. Connect the existing Render backend

In the existing web service's **Environment → Secret Files**, create `oracle-postgres.crt` with the public certificate from the VM. Set these **backend** environment variables and deploy. Existing Blueprint services need these values entered manually when switching to user-managed variables.

| Name | Value |
| --- | --- |
| `DATABASE_URL` | `postgresql+psycopg2://expense_app:PASSWORD@VM_PUBLIC_IP:5432/expense_tracker?sslmode=verify-full&sslrootcert=/etc/secrets/oracle-postgres.crt` |
| `FRONTEND_URL` | The static site's exact HTTPS URL without a trailing slash |

Use the same IP as the certificate. Keep your existing Redis rate-limit service, backend trusted hostname, and signing keys. If Google login is enabled, add `https://YOUR-STATIC-SITE/api/auth/google/callback` to the Google OAuth client's authorized redirect URIs. Password reset links also use the new frontend URL.

The backend runs migrations on startup. Confirm the deploy logs show a successful startup. On the static site, open `/api/health` and check for JSON with status `ok`. This checks routing only. Sign in, create an expense, refresh, then edit and delete the test expense to check the database, login cookies and CSRF. For a restored database, verify an old account and compare its expense count with the export before retiring the source. Share the static site's URL after these checks. The first API request can still take about a minute after inactivity.
