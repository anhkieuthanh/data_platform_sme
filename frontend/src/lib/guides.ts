export interface GuideArticle {
  id: string;
  title: string;
  category: string;
  summary: string;
  content: string;
  errorKeywords: string[];
}

export const guides: GuideArticle[] = [
  {
    id: "docker_localhost_connection",
    title: "Connecting to Host Databases from Docker",
    category: "Docker Network",
    summary: "How to resolve connection refused errors when databases run on the host machine but the backend runs in a Docker container.",
    errorKeywords: ["tip:", "host.docker.internal", "dockerenv"],
    content: `
      <h3>Reason for Error</h3>
      <p>The DataFlow platform runs inside a Docker container (<code>dp-backend</code>). When you input Host as <code>localhost</code> or <code>127.0.0.1</code>, Docker attempts to connect to the container itself rather than your host machine, resulting in a connection refused error.</p>
      
      <h3>How to Fix</h3>
      <ol>
        <li><strong>Change the Host Name:</strong>
          Change the <strong>Host</strong> input value from <code>localhost</code> to <code>host.docker.internal</code>. This tells Docker to route the connection back to your host machine (fully supported on macOS and Windows).
        </li>
        <li><strong>Verify Database Service is Running:</strong>
          Ensure your database service is active and listening on the host.
          <ul>
            <li><strong>MongoDB:</strong> Run <code>docker ps</code> to see if a MongoDB container is running. If not, start one quickly: 
            <pre>docker run -d --name local-mongo -p 27017:27017 mongo:latest</pre>
            </li>
            <li><strong>PostgreSQL / MySQL:</strong> Ensure the local service is running and active on your host.</li>
          </ul>
        </li>
        <li><strong>Verify Database Bind IP Address:</strong>
          Ensure the database is configured to listen to connections from all IP addresses (<code>bind_ip = 0.0.0.0</code> or <code>bind-address = 0.0.0.0</code>) instead of restricting to <code>127.0.0.1</code>.
        </li>
      </ol>
    `
  },
  {
    id: "network_firewall",
    title: "IP Whitelisting & Firewall Configuration",
    category: "Network Connectivity",
    summary: "How to fix 'Connection Refused' or 'Host is Unreachable' errors by whitelisting systems' IP addresses.",
    errorKeywords: ["connection refused", "is the server running", "host is unreachable", "cannot connect"],
    content: `
      <h3>Reason for Error</h3>
      <p>Your source database server is blocking incoming network traffic from external clients (including the DataFlow server) for security reasons.</p>
      
      <h3>How to Fix</h3>
      <ol>
        <li><strong>Identify DataFlow IP:</strong> The outgoing connection IP of DataFlow is <code>127.0.0.1</code> (or the public IP of the server running DataFlow).</li>
        <li><strong>Configure PostgreSQL (pg_hba.conf):</strong>
          <pre># Add the following line to your pg_hba.conf file:\nhost    all             all             [DATAFLOW_IP]/32          md5</pre>
        </li>
        <li><strong>Configure Cloud Firewall (AWS RDS / GCP Cloud SQL):</strong>
          Access Security Groups or Firewall Rules, and add an <strong>Inbound</strong> rule permitting traffic to your database port (PostgreSQL: 5432, MySQL: 3306) from the DataFlow IP.
        </li>
      </ol>
      <p class="mt-4 text-slate-400"><em>Once configured, try clicking "Test Connection" again in DataFlow.</em></p>
    `
  },
  {
    id: "credentials_guide",
    title: "Database Credentials & Authentication",
    category: "Authentication",
    summary: "Steps to resolve incorrect username, password, or account lockout issues.",
    errorKeywords: ["password authentication failed", "access denied for user", "1045"],
    content: `
      <h3>Reason for Error</h3>
      <p>The username or password provided does not match the records on the source database server.</p>
      
      <h3>How to Fix</h3>
      <ol>
        <li>Verify that the password does not contain special characters that might be incorrectly encoded.</li>
        <li><strong>Reset Database Credentials (MySQL):</strong>
          <pre>ALTER USER 'your_user'@'%' IDENTIFIED BY 'new_secure_password';\nFLUSH PRIVILEGES;</pre>
        </li>
        <li><strong>Reset Database Credentials (PostgreSQL):</strong>
          <pre>ALTER USER your_user WITH PASSWORD 'new_secure_password';</pre>
        </li>
      </ol>
      <p class="mt-4">Ensure this user account is active by connecting using client tools such as DBeaver or pgAdmin before entering credentials in DataFlow.</p>
    `
  },
  {
    id: "user_permissions",
    title: "Grant SELECT Privileges on Tables",
    category: "Permissions",
    summary: "How to fix 'Permission Denied' errors by granting read (SELECT) privileges to the database user.",
    errorKeywords: ["permission denied", "select command denied"],
    content: `
      <h3>Reason for Error</h3>
      <p>The database user account successfully authenticated but does not possess the permissions required to read (SELECT) data from target tables.</p>
      
      <h3>How to Fix</h3>
      <ol>
        <li><strong>Grant Permissions (PostgreSQL):</strong>
          <p>Run these SQL statements using a Superuser (postgres) account:</p>
          <pre>-- Grant connection privilege\nGRANT CONNECT ON DATABASE db_name TO user_name;\n\n-- Grant schema usage\nGRANT USAGE ON SCHEMA public TO user_name;\n\n-- Grant SELECT on all existing tables\nGRANT SELECT ON ALL TABLES IN SCHEMA public TO user_name;</pre>
        </li>
        <li><strong>Grant Permissions (MySQL):</strong>
          <pre>GRANT SELECT ON db_name.* TO 'user_name'@'%';\nFLUSH PRIVILEGES;</pre>
        </li>
      </ol>
    `
  },
  {
    id: "database_not_found",
    title: "Database Name Not Found",
    category: "Configuration",
    summary: "Resolving 'Unknown Database' or 'Database does not exist' errors.",
    errorKeywords: ["unknown database", "does not exist"],
    content: `
      <h3>Reason for Error</h3>
      <p>The connection to the database server succeeded, but the database server cannot locate a database with the specified name.</p>
      
      <h3>How to Fix</h3>
      <ol>
        <li>Check for typos or case-sensitivity mismatches (some operating systems differentiate uppercase and lowercase DB names).</li>
        <li>List all databases available on the server using:
          <pre>-- PostgreSQL / MySQL\nSHOW DATABASES; -- Or \\l in PostgreSQL client console</pre>
        </li>
      </ol>
    `
  },
  {
    id: "google_sheets_public",
    title: "Public Google Sheets Sharing",
    category: "SaaS Connectors",
    summary: "How to configure link sharing permissions on Google Sheets so the system can retrieve the spreadsheet data.",
    errorKeywords: ["docs.google.com/spreadsheets", "google_sheets"],
    content: `
      <h3>Connection Requirements</h3>
      <p>DataFlow retrieves data from public Google Sheets or sheets shared in "Viewer" mode.</p>
      
      <h3>How to Configure</h3>
      <ol>
        <li>Open the Google Sheets file you want to sync.</li>
        <li>Click the <strong>Share</strong> button in the top-right corner.</li>
        <li>Under <em>General access</em>, change from <strong>Restricted</strong> to <strong>Anyone with the link</strong>.</li>
        <li>Set the role on the right to <strong>Viewer</strong>.</li>
        <li>Click <strong>Copy link</strong> and paste it into DataFlow.</li>
      </ol>
      <p class="mt-4 text-amber-400">⚠️ Note: Avoid special characters in sheet tab names to ensure the pipeline generates valid schemas.</p>
    `
  },
  {
    id: "s3_seaweedfs_error",
    title: "System Storage Errors (SeaweedFS S3)",
    category: "Infrastructure",
    summary: "S3 storage cluster connection issues, failing to upload intermediate Parquet files.",
    errorKeywords: ["s3", "seaweedfs", "endpointconnectionerror", "boto3", "s3fs"],
    content: `
      <h3>Reason for Error</h3>
      <p>The DataFlow backend failed to connect to the SeaweedFS S3 gateway at port 8333, or the storage partition is out of space.</p>
      
      <h3>How to Fix</h3>
      <ol>
        <li>Verify that the <code>dp-seaweedfs</code> container is running and healthy:
          <pre>docker compose ps seaweedfs</pre>
        </li>
        <li>Visit the SeaweedFS Filer console at <code>http://localhost:8888</code> to inspect partition disk usage.</li>
        <li>If the issue persists, contact the system administrator to check service logs.</li>
      </ol>
    `
  }
];

export function findArticleByError(rawError: string): GuideArticle | undefined {
  if (!rawError) return undefined;
  const errLower = rawError.toLowerCase();
  
  for (const article of guides) {
    for (const keyword of article.errorKeywords) {
      if (errLower.includes(keyword)) {
        return article;
      }
    }
  }
  return undefined;
}
