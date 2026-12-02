import requests
from supabase import create_client, Client
import time
from datetime import datetime

# ১. আপনার তথ্য
APIFY_TOKEN = 'apify_api_FKxkUuQqxQMbnh1Vd0T9aBPOdG33av1xjzTq'
ACTOR_ID = 'hKByXkMQaC5Qt9UMN'
SUPABASE_URL = "https://xilgbswaqdulzxpslywu.supabase.co"
SUPABASE_KEY = "sb_publishable_9I4HXqHt4urEaR91SUE3-g_98BCWvFH"

# Supabase কানেকশন
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def run_apify_actor():
    print("⏳ Apify Actor রান করা হচ্ছে...")
    url = f"https://api.apify.com/v2/acts/{ACTOR_ID}/runs?token={APIFY_TOKEN}"
    
    # আপনার স্ক্র্যাপারের ইনপুট
    payload = {
        "keyword": "Software Engineer",
        "location": "Bangladesh",
        "maxResults": 20 
    }
    
    headers = {"Content-Type": "application/json"}
    response = requests.post(url, json=payload, headers=headers)
    
    if response.status_code != 201:
        print("❌ Apify Actor রান করতে সমস্যা:", response.text)
        return None

    run_data = response.json()
    run_id = run_data['data']['id']
    print(f"✅ Actor রান শুরু হয়েছে। Run ID: {run_id}")

    while True:
        status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={APIFY_TOKEN}"
        status_res = requests.get(status_url).json()
        status = status_res['data']['status']
        
        if status == 'SUCCEEDED':
            print("🎉 Apify রান সফলভাবে শেষ হয়েছে!")
            break
        elif status in ['FAILED', 'ABORTED', 'TIMED-OUT']:
            print(f"❌ Apify রান ব্যর্থ হয়েছে। স্ট্যাটাস: {status}")
            return None
        else:
            print(f"⏳ রান হচ্ছে... স্ট্যাটাস: {status}")
            time.sleep(15)

    dataset_id = status_res['data']['defaultDatasetId']
    dataset_url = f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={APIFY_TOKEN}&format=json"
    
    print("📥 ডেটা ডাউনলোড হচ্ছে...")
    return requests.get(dataset_url).json()

def save_to_supabase(jobs):
    print(f"💾 Supabase-এ ডেটা প্রসেস করা হচ্ছে...")
    success_count = 0
    today_date = datetime.now().strftime("%Y-%m-%d") # অটোমেটিক আজকের তারিখ
    
    for job in jobs:
        title = job.get('title', 'Unknown Title')
        company = job.get('companyName', job.get('company', 'Unknown Company'))
        
        location = 'Unknown'
        if 'location' in job:
            location = job['location'] if isinstance(job['location'], str) else job['location'].get('city', 'Unknown')
            
        apply_link = job.get('link', job.get('url', 'https://example.com'))
        
        job_type = "Non-Government" 
        if "bank" in title.lower() or "government" in company.lower() or "govt" in title.lower():
            job_type = "Government"

        data_to_insert = {
            "title": title,
            "company": company,
            "type": job_type,
            "location": location,
            "source": "LinkedIn",
            "apply_link": apply_link,
            "posted_date": today_date 
        }

        # try-except দিয়ে ডুপ্লিকেট এরর হ্যান্ডেল করা হয়েছে
        try:
            supabase.table('jobs').insert(data_to_insert).execute()
            success_count += 1
        except Exception as e:
            # ডুপ্লিকেট এরর হলে স্কিপ করবে, অন্য এরর হলে প্রিন্ট করবে
            if 'duplicate key' not in str(e):
                print(f"⚠️ সমস্যা: {e}")
            
    print(f"✅ সফলভাবে {success_count} টি নতুন জব সেভ হয়েছে!")

if __name__ == "__main__":
    scraped_jobs = run_apify_actor()
    if scraped_jobs and len(scraped_jobs) > 0:
        save_to_supabase(scraped_jobs)
    else:
        print("⚠️ কোনো ডেটা পাওয়া যায়নি বা রান ব্যর্থ হয়েছে।")