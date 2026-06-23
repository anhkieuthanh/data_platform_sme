import concurrent.futures
import time
import os
import trino.dbapi as trino_api

TRINO_HOST = os.getenv("TRINO_HOST", "trino")
TRINO_PORT = int(os.getenv("TRINO_PORT", "8080"))
CONCURRENT_WORKERS = 50

def run_query(worker_id):
    conn = None
    cursor = None
    start_time = time.time()
    try:
        conn = trino_api.connect(
            host=TRINO_HOST,
            port=TRINO_PORT,
            user="stress_test_user",
            catalog="catalog_iceberg",
            schema="tenant_default_mock_source_db"
        )
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM users")
        result = cursor.fetchone()
        duration = time.time() - start_time
        return True, worker_id, duration, result[0]
    except Exception as e:
        duration = time.time() - start_time
        return False, worker_id, duration, str(e)
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def main():
    print(f"=== Starting Stress Test on SeaweedFS S3 via Trino ===")
    print(f"Target: Trino Host: {TRINO_HOST}:{TRINO_PORT}")
    print(f"Concurrency: {CONCURRENT_WORKERS} concurrent queries")
    
    start_all = time.time()
    success_count = 0
    failure_count = 0
    durations = []
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENT_WORKERS) as executor:
        futures = [executor.submit(run_query, i) for i in range(1, CONCURRENT_WORKERS + 1)]
        
        for future in concurrent.futures.as_completed(futures):
            success, worker_id, duration, res = future.result()
            durations.append(duration)
            if success:
                success_count += 1
                print(f"[Worker {worker_id:02d}] SUCCESS in {duration:.3f}s (Row count={res})")
            else:
                failure_count += 1
                print(f"[Worker {worker_id:02d}] FAILED in {duration:.3f}s - Error: {res}")
                
    total_duration = time.time() - start_all
    avg_duration = sum(durations) / len(durations) if durations else 0
    
    print("\n=== Stress Test Results ===")
    print(f"Total executed queries: {CONCURRENT_WORKERS}")
    print(f"Successful queries: {success_count} ({success_count/CONCURRENT_WORKERS*100:.1f}%)")
    print(f"Failed queries: {failure_count} ({failure_count/CONCURRENT_WORKERS*100:.1f}%)")
    print(f"Average query response time: {avg_duration:.3f}s")
    print(f"Total stress test duration: {total_duration:.3f}s")
    
    if failure_count > 0:
        print("❌ Stress test finished with failures.")
        exit(1)
    else:
        print("✅ Stress test completed successfully! High load handled stably.")
        exit(0)

if __name__ == "__main__":
    main()
