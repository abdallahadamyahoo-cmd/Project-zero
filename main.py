from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types
import os

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# هنجيب المفتاح من إعدادات السيرفر بأمان (Environment Variable)
API_KEY = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=API_KEY)

# 1. قفل الفلترة الصارمة: كل عربية مربوطة بملفها فقط!
CATALOG_PATHS = {
    "kia_cerato_2019": "catalogs/kia_cerato_2019.pdf",
    "hyundai_elantra_2018": "catalogs/hyundai_elantra_2018.pdf",
    "toyota_corolla_2017": "catalogs/toyota_corolla_2017.pdf",
    "nissan_sunny_n17": "catalogs/nissan_sunny_n17.pdf"
}

# كاش لحفظ الملفات المرفوعة لجوجل عشان منرفعهاش كل مرة
UPLOADED_FILES_CACHE = {}

# 2. قاعدة بيانات أكواد OBD-II الموحدة
OBD_DATABASE = {
    "P0300": "تقطيع عشوائي في الإشعال (Random Misfire). الأسباب: 1- البوجيهات، 2- المباين، 3- ضغط طرمبة البنزين أو الرشاشات.",
    "P0171": "خليط الوقود فقير (System Too Lean). الأسباب: 1- تسريب هواء فاكيوم، 2- حساس الهواء MAF، 3- طرمبة البنزين.",
    "P0420": "كفاءة علبة البيئة منخفضة. الأسباب: 1- حساس الشكمان الخلفي، 2- انسداد علبة البيئة."
}

def search_obd_code(code: str) -> str:
    """تبحث في قاعدة بيانات الورشة عن كود عطل السيارة OBD-II وتعيد أسبابه."""
    return OBD_DATABASE.get(code.upper().strip(), "غير مسجل في الجدول السريع، اعتمد على الكتالوج المرفق.")

system_rules = """
أنت كبير مهندسي صيانة سيارات محترف في ورشة حديثة في مصر.
قواعد صارمة:
1. اعتمد فقط على الكتالوج المرفق (إن وُجد) وأداة search_obd_code.
2. ممنوع منعاً باتاً استخدام مواصفات أو أرقام عزم ربط من موديل سيارة أخرى.
3. إذا لم تجد المعلومة في الكتالوج المرفق، قل بوضوح: 'المعلومة دي مش متوفرة في الكتالوج المرفوع حالياً'.
4. رتب خطوات الفحص للميكانيكي من الأرخص والأسهل للأغلى بلهجة مصرية مهنية واضحة.
"""

class Query(BaseModel):
    car_id: str
    problem: str

@app.post("/diagnose")
def diagnose(data: Query):
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API Key غير مضبوط في السيرفر")

    contents_to_send = []
    
    # تطبيق الفلترة الصارمة على الكتالوج
    pdf_path = CATALOG_PATHS.get(data.car_id)
    if pdf_path and os.path.exists(pdf_path):
        if data.car_id not in UPLOADED_FILES_CACHE:
            UPLOADED_FILES_CACHE[data.car_id] = client.files.upload(file=pdf_path)
        contents_to_send.append(UPLOADED_FILES_CACHE[data.car_id])
    else:
        contents_to_send.append("ملاحظة للنظام: لا يوجد كتالوج PDF مرفوع لهذا الموديل حالياً، اعتمد على أكواد OBD القياسية فقط ولا تخمن أي مواصفات ميكانيكية خاصة.")

    contents_to_send.append(f"كود السيارة المختار: {data.car_id}\nالمشكلة أو كود العطل: {data.problem}")

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=contents_to_send,
        config=types.GenerateContentConfig(
            system_instruction=system_rules,
            tools=[search_obd_code],
            temperature=0.1 # حرارة منخفضة جداً لمنع الفتي والهلوسة
        )
    )
    return {"reply": response.text}
