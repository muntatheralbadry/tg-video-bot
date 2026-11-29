# بوت تحميل الفيديوهات (تلگرام)

بوت يستلم رابط فيديو عام (يوتيوب، تك توك، انستگرام، إكس، فيسبوك...) ويرجّع الملف بأعلى دقة متوفرة، بدون أي حساب للمستخدم.

## المميزات
- أعلى دقة: ينزّل أفضل فيديو + أفضل صوت ويدمجهم mp4.
- يرسل النتيجة **كملف** (وليس كفيديو) حتى تلگرام ما يضغط الجودة.
- إذا الملف أكبر من 50 ميگابايت يحاول تلقائياً بجودة أقل تناسب الحد.
- رسائل البوت بالعربي.

## الاستضافة المجانية على Render (بدون بطاقة بنكية)

تحتاج 3 حسابات مجانية: GitHub وRender وUptimeRobot.

### 1) GitHub
1. سجّل حساب مجاني على github.com
2. اعمل مستودع جديد (New repository) باسم مثل `tg-video-bot` وخلّيه Public
3. ارفع ملفات هذا المجلد (Add file > Upload files): bot.py وrequirements.txt وDockerfile

### 2) Render
1. سجّل حساب مجاني على render.com (إيميل فقط، بدون بطاقة)
2. New > Web Service
3. اختار "Public Git repository" والصق رابط المستودع
4. Render يكشف Dockerfile تلقائياً. اختار الخطة **Free**
5. بقسم Environment Variables أضف: المفتاح `BOT_TOKEN` والقيمة = توكن البوت من BotFather
6. اضغط Deploy وانتظر دقائق. بعدها انسخ رابط الخدمة (مثل https://tg-video-bot.onrender.com)

### 3) UptimeRobot (حتى ما ينام البوت)
الخطة المجانية بRender توقف الخدمة بعد 15 دقيقة بدون زيارات، والبوت ما يشتغل وهو نائم.
1. سجّل حساب مجاني على uptimerobot.com
2. Add New Monitor > نوع HTTP(s)
3. الصق رابط خدمتك بRender، والفترة 5 دقائق

## حدود
- حد تلگرام للبوتات: **50 ميگابايت** للملف المُرسل. ريلز ومقاطع قصيرة تكفي.
- الروابط العامة فقط؛ الخاص أو اللي يحتاج تسجيل دخول ما ينزل.
- إذا الاستخدام ثقيل جداً Render ممكن توقف الخدمة المجانية؛ للاستخدام الشخصي تمام.

## تشغيل على سيرفر خاص (بديل)
عندك VPS؟ استخدم videobot.service وrun.sh بدل Render:
```bash
sudo apt install -y python3 python3-pip ffmpeg
pip3 install -r requirements.txt
echo "التوكن" > token.txt && chmod 600 token.txt
sudo cp videobot.service /etc/systemd/system/
sudo systemctl enable --now videobot
```
