# Unsaidbyvir — 100% Free Shayari Auto-Poster (Instagram + Facebook Page)

ये प्रोजेक्ट रोज़ **सुबह 9:00 बजे और रात 8:00 बजे (IST)** खुद-ब-खुद नई हिंदी शायरी लिखकर, सुंदर इमेज कार्ड बनाकर **Instagram (`@unsaidbyvir`)** और **Facebook Page (`Unsaidbyvir`)** दोनों पर **बिल्कुल फ्री** में पोस्ट करता है।

---

## Step 1: Never-Expiring Token और IDs निकालें (सिर्फ 1 बार)

टर्मिनल में इस फोल्डर के अंदर चलाएं:
```bash
pip install -r requirements.txt
python get_long_token.py
```
ये आपसे पूछेगा:
1. **Meta App ID** (`ShayariAutoPoster` → **App settings → Basic**)
2. **Meta App Secret** (उसी पेज पर **Show** करके कॉपी करें)
3. **Short-lived Token** (जो आपने अभी Graph API Explorer से निकाला)

बदले में ये आपको 3 चीज़ें देगा:
- `META_PAGE_TOKEN` (ये कभी expire नहीं होता!)
- `FB_PAGE_ID`
- `IG_USER_ID`

*(इन्हें किसी के साथ शेयर मत करना।)*

---

## Step 2: Free Gemini API Key लें (नई शायरी के लिए)

1. [aistudio.google.com/apikey](https://aistudio.google.com/apikey) पर जाएं (Google से लॉगिन करें)।
2. **Create API key** दबाएं — बिल्कुल फ्री है।

---

## Step 3: पहले अपने लैपटॉप पर इमेज टेस्ट करें (बिना पोस्ट किए)

```bash
python generate_and_post.py --dry-run
```
आपकी सुंदर शायरी इमेज यहाँ बन जाएगी: `output/latest_post.jpg`

---

## Step 4: GitHub Actions पर 100% फ्री ऑटोमेशन चालू करें

1. [github.com](https://github.com/) पर एक **Public** नया repo बनाएं (जैसे `unsaidbyvir-autoposter`)।
   *(Public होने से आपकी जनरेटेड इमेज को Instagram API के लिए फ्री URL अपने-आप मिल जाएगा — कोई Cloudinary अकाउंट भी ज़रूरी नहीं!)*
2. इस फोल्डर की सारी फाइलें उस repo में अपलोड/push कर दें।
3. Repo में जाएं → **Settings → Secrets and variables → Actions → New repository secret** और ये 4 Secrets जोड़ें:
   - `META_PAGE_TOKEN`
   - `FB_PAGE_ID`
   - `IG_USER_ID`
   - `GEMINI_API_KEY`
4. अब **Actions** टैब में जाएं → **Unsaidbyvir Auto-Post (IG + FB)** → **Run workflow** पर क्लिक करके पहला लाइव टेस्ट करें!

बस! उसके बाद **लैपटॉप बंद रहने पर भी** ये रोज़ तय समय पर खुद पोस्ट करता रहेगा।

---

### टाइमिंग बदलनी हो तो?
`.github/workflows/autopost.yml` में `cron` लाइन बदल दें (UTC टाइम है, IST = UTC + 5:30):
- `'30 3 * * *'` = सुबह **9:00 AM IST**
- `'30 14 * * *'` = रात **8:00 PM IST**
