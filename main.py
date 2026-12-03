import requests
from supabase import create_client, Client
import time
from datetime import datetime

# ১. আপনার তথ্য
APIFY_TOKEN = 'apify_api_FKxkUuQqxQMbnh1Vd0T9aBPOdG33av1xjzTq'
SUPABASE_URL = "https://xilgbswaqdulzxpslywu.supabase.co"
SUPABASE_KEY = "sb_publishable_9I4HXqHt4urEaR91SUE3-g_98BCWvFH"

# Supabase কানেকশন
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ২. Apify Actor রান করার ফাংশন
def fetch_apify_data(actor_id, payload, source_name):
    print(f"\n⏳ {source_name} থেকে ডেটা আনা হচ্ছে...")
    url = f"https://api.apify.com/v2/acts/{actor_id}/runs?token={APIFY_TOKEN}"
    headers = {"Content-Type": "application/json"}
    
    response = requests.post(url, json=payload, headers=headers)
    if response.status_code != 201:
        print(f"❌ {source_name} Actor রান করতে সমস্যা:", response.text)
        return []

    run_data = response.json()
    run_id = run_data['data']['id']
    print(f"✅ {source_name} Actor রান শুরু হয়েছে। Run ID: {run_id}")

    while True:
        status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={APIFY_TOKEN}"
        status_res = requests.get(status_url).json()
        status = status_res['data']['status']
        
        if status == 'SUCCEEDED':
            print(f"🎉 {source_name} রান সফলভাবে শেষ হয়েছে!")
            break
        elif status in ['FAILED', 'ABORTED', 'TIMED-OUT']:
            print(f"❌ {source_name} রান ব্যর্থ হয়েছে। স্ট্যাটাস: {status}")
            return []
        else:
            print(f"⏳ {source_name} রান হচ্ছে... স্ট্যাটাস: {status}")
            time.sleep(15)

    dataset_id = status_res['data']['defaultDatasetId']
    dataset_url = f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={APIFY_TOKEN}&format=json"
    
    print(f"📥 {source_name} ডেটা ডাউনলোড হচ্ছে...")
    return requests.get(dataset_url).json()


# ৩. ডেটা প্রসেস এবং Supabase-এ সেভ করার ফাংশন
def save_to_supabase(jobs, source_name):
    if not jobs:
        return
    print(f"💾 {source_name} এর {len(jobs)} টি জব প্রসেস করা হচ্ছে...")
    success_count = 0
    today_date = datetime.now().strftime("%Y-%m-%d")
    
    for job in jobs:
        title = job.get('title', job.get('jobTitle', 'Unknown Title'))
        company = job.get('companyName', job.get('company', 'Unknown Company'))
        
        location = 'Unknown'
        if 'location' in job:
            if isinstance(job['location'], str):
                location = job['location']
            elif isinstance(job['location'], dict):
                location = job['location'].get('city', job['location'].get('name', 'Unknown'))
        
        apply_link = job.get('link', job.get('apply_url', job.get('url', job.get('jobUrl', 'https://example.com'))))
        
        # 💡 নতুন লজিক: ডেসক্রিপশন খুঁজে বের করা
        # Apify-র বিভিন্ন Actor ডেসক্রিপশনকে বিভিন্ন নামে রাখে (description, jobDescription, details)
        description = job.get('description', job.get('jobDescription', job.get('details', 'No description available.')))
        
        # যদি ডেসক্রিপশন খুব ছোট বা খালি থাকে, তবে ডিফল্ট মেসেজ
        if not description or len(str(description).strip()) < 10:
            description = "⚠️ Description not available. Please click 'Apply Now' to read the full details on the official website."

        job_type = "Non-Government" 
        if "bank" in title.lower() or "government" in company.lower() or "govt" in title.lower():
            job_type = "Government"

        data_to_insert = {
            "title": title,
            "company": company,
            "type": job_type,
            "location": location,
            "source": source_name,
            "apply_link": apply_link,
            "posted_date": today_date,
            "description": description # 💡 নতুন ফিল্ড যোগ করা হলো
        }

        try:
            supabase.table('jobs').insert(data_to_insert).execute()
            success_count += 1
        except Exception as e:
            if 'duplicate key' not in str(e):
                print(f"⚠️ একটি জব সেভ করতে সমস্যা: {e}")
            
    print(f"✅ {source_name} থেকে সফলভাবে {success_count} টি নতুন জব সেভ হয়েছে!")


# ৪. মেইন এক্সিকিউশন
if __name__ == "__main__":
    # লিংকডইন সেটআপ
    linkedin_actor = 'hKByXkMQaC5Qt9UMN' 
    linkedin_payload = {
        "keyword": "Software Engineer",
        "location": "Bangladesh",
        "maxResults": 10 
    }
    
    # বিডিজবস সেটআপ
    bdjobs_actor = 'vero-api/bdjobs-jobs-scraper' 
    bdjobs_payload = {
        "keyword": "Software Engineer",
        "maxItems": 10 
    }

    # রান শুরু
    linkedin_jobs = fetch_apify_data(linkedin_actor, linkedin_payload, "LinkedIn")
    bdjobs_jobs = fetch_apify_data(bdjobs_actor, bdjobs_payload, "BDJobs")
    
    save_to_supabase(linkedin_jobs, "LinkedIn")
    save_to_supabase(bdjobs_jobs, "BDJobs")
    
    print("\n🎉 সব কাজ সম্পন্ন!")
