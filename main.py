import requests
from supabase import create_client, Client
import time
from datetime import datetime

# ১. আপনার তথ্য
APIFY_TOKEN = 'apify_api_FKxkUuQqxQMbnh1Vd0T9aBPOdG33av1xjzTq'
SUPABASE_URL = "https://xilgbswaqdulzxpslywu.supabase.co"
SUPABASE_KEY = "sb_publishable_9I4HXqHt4urEaR91SUE3-g_98BCWvFH"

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
        # 💡 Google Jobs-এর ফিল্ডের নামগুলো এখানে চেক করা হচ্ছে
        title = job.get('job_title', job.get('title', job.get('jobTitle', 'Unknown Title')))
        company = job.get('company_name', job.get('companyName', job.get('company', 'Unknown Company')))
        
        location = 'Unknown'
        if 'location' in job:
            if isinstance(job['location'], str):
                location = job['location']
            elif isinstance(job['location'], dict):
                location = job['location'].get('city', job['location'].get('name', 'Unknown'))
        
        # লিংক বের করা (URL ফিল্ডসহ)
        apply_link = job.get('URL', job.get('link', job.get('apply_url', job.get('url', job.get('jobUrl', job.get('job_url', 'https://example.com'))))))
        
        # ডেসক্রিপশন বের করার লজিক
        description = job.get('description', 
                      job.get('jobDescription', 
                      job.get('details', '')))
        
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
            "description": str(description)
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
    
    # ================= ১. বিডিজবস =================
    print("--- বিডিজবস প্রসেস শুরু ---")
    bdjobs_actor = 'vero-api/bdjobs-jobs-scraper' 
    bdjobs_payload = {
        "keywords": "Software Engineer", 
        "country": "bd",
        "maxItems": 5,
        "fetchExtraJobInfo": True 
    }
    bdjobs_jobs = fetch_apify_data(bdjobs_actor, bdjobs_payload, "BDJobs")
    save_to_supabase(bdjobs_jobs, "BDJobs")

    # ================= ২. লিংকডইন =================
    print("\n--- লিংকডইন প্রসেস শুরু ---")
    linkedin_search_actor = 'hKByXkMQaC5Qt9UMN' 
    linkedin_search_payload = {
        "keyword": "Software Engineer",
        "location": "Bangladesh",
        "maxResults": 5 
    }
    search_results = fetch_apify_data(linkedin_search_actor, linkedin_search_payload, "LinkedIn Search")
    
    linkedin_jobs = []
    if search_results:
        job_urls = [job.get('link') for job in search_results if job.get('link')]
        
        for idx, url in enumerate(job_urls):
            print(f"🔍 লিংকডইন জব {idx+1}/{len(job_urls)} এর ডিটেইলস আনা হচ্ছে...")
            linkedin_detail_actor = 'bestscrapers/linkedin-job-details-scraper' 
            linkedin_detail_payload = {
                "job_url": url
            }
            
            detail_res = fetch_apify_data(linkedin_detail_actor, linkedin_detail_payload, f"LinkedIn Detail {idx+1}")
            if detail_res and len(detail_res) > 0:
                linkedin_jobs.extend(detail_res)
            time.sleep(2) 
    
    if not linkedin_jobs and search_results:
        linkedin_jobs = search_results

    save_to_supabase(linkedin_jobs, "LinkedIn")
    
    # ================= ৩. গুগল জবস =================
    print("\n--- গুগল জবস প্রসেস শুরু ---")
    google_actor = 'orgupdate/google-jobs-scraper' 
    google_payload = {
        "includeKeyword": "Software Engineer", 
        "locationName": "Bangladesh",
        "pagesToFetch": 1, # ১ পেজ = প্রায় ১০টা জব
        "datePosted": "week" # "all" দিলে সব জব আসবে
    }
    google_jobs = fetch_apify_data(google_actor, google_payload, "Google Jobs")
    save_to_supabase(google_jobs, "Google Jobs")
    
    print("\n🎉 সব কাজ সম্পন্ন!")
