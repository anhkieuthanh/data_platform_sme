import re

def friendly_error_parser(raw_err: str) -> str:
    """Phân tích lỗi traceback thô thành thông báo thân thiện bằng tiếng Anh."""
    if not raw_err:
        return "Unknown error or no detailed description available."
        
    raw_err_lower = raw_err.lower()
    
    # Extract specific tips inside parentheses if available (e.g. automatically generated Docker tip)
    custom_tip = ""
    tip_match = re.search(r'\((tip:[^)]+)\)', raw_err, re.IGNORECASE)
    if tip_match:
        custom_tip = f" ({tip_match.group(1)})"
    
    if "connection refused" in raw_err_lower or "is the server running" in raw_err_lower or "host is unreachable" in raw_err_lower or "cannot connect" in raw_err_lower or "autoreconnect" in raw_err_lower or "serverselectiontimeoutms" in raw_err_lower:
        return "Could not connect to the source database. Please check the Host IP, Port, or database firewall configurations." + custom_tip
    
    if "password authentication failed" in raw_err_lower or "access denied for user" in raw_err_lower or "1045" in raw_err_lower or "authentication failed" in raw_err_lower:
        return "Incorrect username or password for the source database. Please verify and update your credentials."
        
    if ("does not exist" in raw_err_lower and "database" in raw_err_lower) or "unknown database" in raw_err_lower:
        return "Database name not found on the source server. Please verify the database name."
        
    if ("relation" in raw_err_lower and "does not exist" in raw_err_lower) or ("table" in raw_err_lower and "doesn't exist" in raw_err_lower):
        return "The selected table or collection does not exist or has been deleted from the source database."
        
    if "permission denied" in raw_err_lower or "select command denied" in raw_err_lower:
        return "The database account does not have sufficient read (SELECT) privileges on the selected tables/collections."
        
    if "s3" in raw_err_lower or "seaweedfs" in raw_err_lower or "endpointconnectionerror" in raw_err_lower or "boto3" in raw_err_lower or "s3fs" in raw_err_lower:
        return "System encountered an error storing Parquet files in SeaweedFS S3. Please check the storage infrastructure status."
        
    if "trino" in raw_err_lower or "gravitino" in raw_err_lower or "iceberg" in raw_err_lower:
        return "Failed to synchronize table schema to Iceberg or register Metadata with Apache Gravitino. Please verify Trino/Gravitino services."
        
    return f"An error occurred during data ingestion and synchronization. Error detail: {raw_err}"
