# XAMPP MariaDB

Open [phpMyAdmin](http://localhost/phpmyadmin) locally. Check the configured port (3306 in the inspected my.ini), version, existing databases and user accounts before setup. Use a privileged local session only for provisioning. For a fresh installation replace all three placeholders with distinct random passwords before executing.

```sql
SELECT VERSION(), @@port;
SHOW DATABASES;
SELECT User,Host FROM mysql.user WHERE User LIKE 'opsdesk%';
```

```sql
CREATE DATABASE opsdesk CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE opsdesk_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'opsdesk_app'@'localhost' IDENTIFIED BY 'REPLACE_APP';
CREATE USER 'opsdesk_migrate'@'localhost' IDENTIFIED BY 'REPLACE_MIGRATION';
CREATE USER 'opsdesk_test'@'localhost' IDENTIFIED BY 'REPLACE_TEST';
GRANT SELECT, INSERT, UPDATE, DELETE ON opsdesk.* TO 'opsdesk_app'@'localhost';
GRANT ALL ON opsdesk.* TO 'opsdesk_migrate'@'localhost';
GRANT ALL ON `opsdesk\_test`.* TO 'opsdesk_test'@'localhost';
GRANT ALL ON `opsdesk\_test\_restore`.* TO 'opsdesk_test'@'localhost';
```

Keep the database local. Check host matching if authentication fails. Never put a root password into Flask. Run migrations from backend as documented in the README. Inspect alembic_version for revision 0001. Use Flask-Migrate for future changes and review generated revisions before upgrading.

## Schema

[Models](../backend/app/models.py) define the exact columns and indexes. InnoDB foreign keys connect roles to users, users to refresh_sessions and audit_logs, categories to tickets, and users to tickets as requester and optional assignee. Comments, attachments, ticket_history and notifications reference tickets and their respective authors or recipients. Timestamps are UTC. The version column and locked rows guard workflow updates. Inactive categories and users retain historical references. Opaque storage keys map attachment metadata to files.

## Recovery drill

Stop application writes. Export opsdesk with structure and data using phpMyAdmin custom SQL export, omitting CREATE DATABASE and USE statements. Copy the private upload folder at the same point in time. Store both securely outside the repository. Create a separate empty opsdesk_restore schema with the same collation, inspect the SQL for references to the original schema and import into the restore schema only. Copy uploads to a separate restore folder. Use a dedicated restore account with permissions only on the copy, DB_NAME=opsdesk_restore, the copied UPLOAD_DIRECTORY and a fresh JWT secret. Compare table counts, revision, attachment sizes and file hashes, then sign in and check ticket history and downloads. Keep the original untouched.
