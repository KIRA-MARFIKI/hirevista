# service/gen_ai_chain.py
import os
import logging
import json
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser, JsonOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from admins.models import JobPosting
from langchain_core.runnables import RunnablePassthrough
import concurrent.futures


logger = logging.getLogger(__name__)

class JobMatch(BaseModel):
    posisi: str = Field(description="Judul posisi pekerjaan yang dinilai.")
    kecocokan_persen: int = Field(description="Skor kecocokan dalam persentase (0-100).")
    alasan: str = Field(description="Satu kalimat alasan singkat untuk skor yang diberikan.")

class AnalisisCV(BaseModel):
    koreksi_dan_penyempurnaan: Dict[str, Any] = Field(description="Objek JSON dari data CV yang sudah dikoreksi dan disempurnakan oleh AI.")
    kekuatan_utama: List[str] = Field(description="Tiga poin kekuatan utama dari CV berdasarkan data yang sudah disempurnakan.")
    area_perbaikan: List[str] = Field(description="Tiga poin saran perbaikan yang konkret untuk kandidat.")
    top_5_posisi: List[JobMatch] = Field(description="Daftar 5 posisi pekerjaan paling cocok dari kriteria yang diberikan.")

class CVAnalyzer:
    def __init__(self, company_id: int):
        self.company_id = company_id
        self.output_parser = PydanticOutputParser(pydantic_object=AnalisisCV)
        self.llm_providers = self._initialize_llms()

    def _initialize_llms(self) -> List[Dict[str, Any]]:
        providers = []
        gemini_configs = [
            # Single Gemini API key with multiple model attempts
            {"key_name": "GEMINI_API_KEY", "model_id": "gemini-1.5-pro"},
            {"key_name": "GEMINI_API_KEY", "model_id": "gemini-1.5-flash"},
            {"key_name": "GEMINI_API_KEY", "model_id": "gemini-pro"},
        ]
        
        # Initialize Gemini providers with retry logic
        initialized_models = set()  # Track initialized model+key combinations
        
        for config in gemini_configs:
            key = os.getenv(config["key_name"])
            if not key or not key.strip():
                continue
                
            model_id = config["model_id"]
            model_key = f"{model_id}:{key}"
            
            # Skip if we've already initialized this model+key combination
            if model_key in initialized_models:
                continue
                
            try:
                logger.info(f"Mencoba inisialisasi Gemini {model_id} dengan kunci: {config['key_name']}...")
                
                # Configure the model with appropriate settings
                model = ChatGoogleGenerativeAI(
                    model=model_id,
                    temperature=0.1,
                    google_api_key=key,
                    max_retries=2,
                    request_timeout=30,
                )
                
                # Test the connection with a simple prompt
                model.invoke("Test connection")
                
                # If we get here, the key is valid
                provider_name = f"Gemini-{model_id}-{config['key_name']}"
                providers.append({
                    "name": provider_name,
                    "model": model,
                    "priority": 0 if "flash" in model_id and "8b" not in model_id else 1  # Higher priority for non-8b models
                })
                
                # Add to initialized set
                initialized_models.add(model_key)
                logger.info(f"✅ Berhasil menginisialisasi Gemini {model_id} dengan kunci: {config['key_name']}")
                
            except Exception as e:
                error_msg = str(e).lower()
                if 'quota' in error_msg or 'limit' in error_msg:
                    logger.warning(f"⚠️  Kunci {config['key_name']} habis kuota untuk model {model_id}")
                else:
                    logger.error(f"❌ Gagal inisialisasi Gemini {model_id} dengan kunci {config['key_name']}: {str(e)}")
                continue
        
        # Sort providers by priority (non-8b models first) and then by key order
        providers.sort(key=lambda x: x.get('priority', 1))
        
        # Add Groq providers as fallback
        groq_configs = [
            {"key_name": "GROQ_API_KEY", "model_id": "llama-3.3-70b-versatile"},
            {"key_name": "GROQ_API_KEY", "model_id": "mixtral-8x7b-32768"},
            {"key_name": "GROQ_API_KEY", "model_id": "gemma2-9b-it"},
        ]

        # Initialize Groq providers
        for config in groq_configs:
            key = os.getenv(config["key_name"])
            if key and key.strip():
                try:
                    logger.info(f"Mencoba inisialisasi Groq dengan kunci: {config['key_name']}...")
                    # Test the API key with a simple request
                    test_model = ChatOpenAI(
                        model=config["model_id"],
                        api_key=key,
                        base_url="https://api.groq.com/openai/v1",
                        temperature=0.1,
                    )
                    # Test the connection with a simple prompt
                    test_model.invoke("Test connection")
                    
                    # If we get here, the key is valid
                    providers.append({
                        "name": f"Groq-{config['model_id']}",
                        "model": test_model
                    })
                    logger.info(f"Berhasil menginisialisasi Groq dengan kunci: {config['key_name']}")
                except Exception as e:
                    logger.error(f"Gagal inisialisasi Groq {config['key_name']}: {str(e)}")
                    continue
        
        # Add Hugging Face providers as additional fallback
        hf_configs = [
            {"key_name": "HUGGINGFACE_API_KEY", "model_id": "mistralai/Mistral-7B-Instruct-v0.3"},
            {"key_name": "HUGGINGFACE_API_KEY", "model_id": "meta-llama/Llama-3.2-3B-Instruct"},
        ]

        # Initialize Hugging Face providers
        for config in hf_configs:
            key = os.getenv(config["key_name"])
            if key and key.strip():
                try:
                    logger.info(f"Mencoba inisialisasi Hugging Face dengan kunci: {config['key_name']}...")
                    # Test the API key with a simple request
                    test_model = ChatOpenAI(
                        model=config["model_id"],
                        api_key=key,
                        base_url="https://api-inference.huggingface.co/v1",
                        temperature=0.1,
                    )
                    # Test the connection with a simple prompt
                    test_model.invoke("Test connection")
                    
                    # If we get here, the key is valid
                    providers.append({
                        "name": f"HF-{config['model_id'].split('/')[-1]}",
                        "model": test_model
                    })
                    logger.info(f"Berhasil menginisialisasi Hugging Face dengan kunci: {config['key_name']}")
                except Exception as e:
                    logger.error(f"Gagal inisialisasi Hugging Face {config['key_name']}: {str(e)}")
                    continue
                
        if not providers:
            raise RuntimeError("Tidak ada API Key yang valid ditemukan untuk layanan AI.")
            
        logger.info(f"Berhasil menginisialisasi {len(providers)} penyedia layanan AI.")
        return providers

    def _get_job_context(self) -> str:
        """Mendapatkan konteks lowongan pekerjaan yang relevan."""
        from admins.models import JobPosting
        
        # Ambil lowongan dari perusahaan yang sama
        company_jobs = JobPosting.objects.filter(
            company_id=self.company_id,
            is_active=True
        ).values('title', 'requirements', 'description')[:10]  # Batasi jumlah lowongan yang diambil
        
        if not company_jobs:
            # Jika tidak ada lowongan dari perusahaan ini, ambil dari perusahaan lain
            company_jobs = JobPosting.objects.filter(
                is_active=True
            ).values('title', 'requirements', 'description')[:10]
        
        job_context = []
        for job in company_jobs:
            job_context.append(
                f"Judul: {job['title']}\n"
                f"Persyaratan: {job['requirements']}\n"
                f"Deskripsi: {job['description']}\n"
                "----\n"
            )
        
        return "\n".join(job_context) if job_context else "Tidak ada informasi lowongan yang tersedia."

    def _get_prompt_template(self) -> ChatPromptTemplate:
        """Membuat prompt template untuk analisis dan penyempurnaan CV."""
        system_prompt = """
        Anda adalah seorang Manajer HR Senior yang sangat berpengalaman dan teliti.
        Tugas Anda adalah me-review hasil kerja dari sistem parsing CV otomatis (gabungan dari OCR, NLP, dan analisis manual).
        Anda harus memvalidasi, mengoreksi, dan menyempurnakan data JSON yang diberikan berdasarkan teks CV asli.
        Setelah itu, berikan analisis strategis seolah-olah Anda akan mempresentasikannya ke direktur.
        Hasilkan output HANYA dalam format JSON yang valid sesuai instruksi, tanpa tambahan teks atau penjelasan apapun.
        """
        
        human_prompt = """
        Harap review dan sempurnakan analisis awal CV berikut ini.
        --- TEKS CV ASLI (SUMBER KEBENARAN) ---
        {cv_text}
        ---
        --- DATA HASIL PARSING AWAL (UNTUK DIREVIEW) ---
        {initial_parsed_data}
        ---
        --- KONTEKS LOWONGAN PEKERJAAN ---
        {job_context}
        ---
        
        LANGKAH-LANGKAH:
        1. Validasi dan sempurnakan data parsing awal berdasarkan teks CV asli
        2. Pastikan format data konsisten dan lengkap
        3. Koreksi kesalahan parsing jika ada
        4. Berikan analisis kekuatan dan area perbaikan
        5. Rekomendasikan 5 posisi terbaik beserta persentase kecocokan
        
        Format output yang diharapkan dalam JSON:
        {{
            "koreksi_dan_penyempurnaan": {{  // Data CV yang sudah dikoreksi dan disempurnakan
                "nama_lengkap": "string",
                "alamat": "string",
                "emails": ["string"],
                "phones": ["string"],
                "pendidikan": [{{"institusi": "string", "jurusan": "string", "tahun_lulus": "string"}}],
                "pengalaman": [{{"jabatan": "string", "perusahaan": "string", "tahun": "string"}}],
                "keahlian": ["string"],
                "sertifikasi": ["string"]
            }},
            "kekuatan_utama": ["string"],  // 3 poin kekuatan utama
            "area_perbaikan": ["string"],  // 3 poin area perbaikan
            "top_5_posisi": [
                {{
                    "posisi": "string",
                    "kecocokan_persen": number,
                    "alasan": "string"
                }}
            ]
        }}
        """
        
        return ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", human_prompt)
        ])

    def _create_error_response(self, message: str, details: Optional[Dict] = None) -> AnalisisCV:
        """
        Membuat respons error yang konsisten.
        
        Args:
            message: Pesan error utama
            details: Detail tambahan tentang error (opsional)
            
        Returns:
            Objek AnalisisCV dengan informasi error
        """
        error_data = {
            "error": message,
            "success": False,
            "timestamp": datetime.now().isoformat()
        }
        
        if details:
            error_data["details"] = details
            
        logger.error(f"❌ {message}" + (f"\nDetails: {json.dumps(details, indent=2)}" if details else ""))
        
        return AnalisisCV(
            koreksi_dan_penyempurnaan={"error": message, "details": details},
            kekuatan_utama=[],
            area_perbaikan=[],
            top_5_posisi=[]
        )
        
    def _normalize_percentages(self, positions: List[Dict]) -> List[Dict]:
        """Memastikan setiap `kecocokan_persen` unik (tidak ada duplikat) dan valid (0-100).
        Menangani kasus None dan tipe data yang tidak valid.
        """
        if not positions:
            return []
            
        # Pastikan positions adalah list of dict
        if not all(isinstance(p, dict) for p in positions):
            positions = [p.dict() if hasattr(p, 'dict') else p for p in positions]
            
        # Filter out invalid positions
        valid_positions = []
        for pos in positions:
            if not isinstance(pos, dict):
                continue
                
            # Pastikan posisi memiliki field yang diperlukan
            pos = {
                'posisi': str(pos.get('posisi', 'Posisi Tidak Diketahui')).strip(),
                'kecocokan_persen': self._safe_get_percentage(pos.get('kecocokan_persen')),
                'alasan': str(pos.get('alasan', 'Tidak ada alasan tersedia')).strip()
            }
            valid_positions.append(pos)
            
        # Jika tidak ada posisi valid, kembalikan default
        if not valid_positions:
            return [
                {"posisi": "IT Support", "kecocokan_persen": 0, "alasan": "Posisi default"},
                {"posisi": "Technical Support", "kecocokan_persen": 0, "alasan": "Posisi default"},
                {"posisi": "Helpdesk", "kecocokan_persen": 0, "alasan": "Posisi default"},
                {"posisi": "Network Technician", "kecocokan_persen": 0, "alasan": "Posisi default"},
                {"posisi": "System Administrator", "kecocokan_persen": 0, "alasan": "Posisi default"}
            ]
            
        # Urutkan dari persentase tertinggi ke terendah
        valid_positions.sort(key=lambda x: x['kecocokan_persen'], reverse=True)
        
        # Pastikan ada tepat 5 posisi
        while len(valid_positions) < 5:
            valid_positions.append({
                'posisi': f"Posisi {len(valid_positions) + 1}", 
                'kecocokan_persen': 0, 
                'alasan': 'Posisi default'
            })
            
        # Potong maksimal 5 posisi
        valid_positions = valid_positions[:5]
        
        # Pastikan persentase unik
        used_percentages = set()
        for pos in valid_positions:
            original = max(0, min(100, pos['kecocokan_persen']))
            while original in used_percentages and original > 0:
                original -= 1
            pos['kecocokan_persen'] = original
            used_percentages.add(original)
            
        return valid_positions
        
    def _safe_get_percentage(self, value) -> int:
        """Mengkonversi nilai persentase ke integer dengan aman."""
        try:
            if value is None:
                return 0
            return max(0, min(100, int(float(value))))
        except (ValueError, TypeError):
            return 0
            
    def _merge_analyses(self, analyses: List["AnalisisCV"]) -> "AnalisisCV":
        """Gabungkan hasil dari beberapa provider: ambil persentase tertinggi per posisi.
        
        Args:
            analyses: Daftar hasil analisis dari berbagai provider
            
        Returns:
            AnalisisCV: Hasil analisis yang sudah digabungkan
            
        Raises:
            ValueError: Jika tidak ada analisis yang valid
        """
        if not analyses:
            raise ValueError("Tidak ada data analisis yang bisa digabungkan")
            
        # Filter analisis yang valid
        valid_analyses = [a for a in analyses if a and hasattr(a, 'top_5_posisi')]
        if not valid_analyses:
            raise ValueError("Tidak ada analisis valid yang bisa digabungkan")
            
        logger.info(f"Menggabungkan {len(valid_analyses)} analisis valid")

        # Gunakan analisis pertama sebagai basis
        base = valid_analyses[0]
        
        # Inisialisasi map untuk menyimpan posisi unik dengan persentase tertinggi
        pos_map = {}
        
        # Kumpulkan semua posisi dari semua analisis
        for analysis in valid_analyses:
            positions = analysis.top_5_posisi
            if not positions:
                continue
                
            for job_match in positions:
                # Handle both dict and JobMatch object
                if hasattr(job_match, 'dict'):
                    pos_data = job_match.dict()
                elif isinstance(job_match, dict):
                    pos_data = job_match
                else:
                    continue
                    
                # Normalisasi data posisi
                pos_name = str(pos_data.get('posisi', '')).strip()
                if not pos_name:
                    continue
                    
                persen = self._safe_get_percentage(pos_data.get('kecocokan_persen'))
                alasan = str(pos_data.get('alasan', '')).strip() or 'Tidak ada alasan tersedia'
                
                # Gunakan posisi dengan persentase tertinggi
                key = pos_name.lower()
                if key not in pos_map or persen > pos_map[key]['kecocokan_persen']:
                    pos_map[key] = {
                        'posisi': pos_name,
                        'kecocokan_persen': persen,
                        'alasan': alasan
                    }

        # Konversi ke list dan urutkan berdasarkan persentase tertinggi
        merged_positions = sorted(
            pos_map.values(),
            key=lambda x: x['kecocokan_persen'],
            reverse=True
        )
        
        # Normalisasi persentase dan pastikan ada 5 posisi
        normalized_positions = self._normalize_percentages(merged_positions)
        
        # Konversi ke JobMatch objects
        try:
            job_match_objects = [JobMatch(**pos) for pos in normalized_positions]
        except Exception as e:
            logger.error(f"Gagal membuat JobMatch: {e}")
            # Fallback ke posisi default jika gagal
            job_match_objects = [
                JobMatch(posisi=f"Posisi {i+1}", kecocokan_persen=0, alasan="Posisi default")
                for i in range(5)
            ]

        # Gabungkan komentar dari semua analisis yang ada
        all_koreksi = []
        all_kekuatan = []
        all_perbaikan = []
        
        for analysis in valid_analyses:
            if hasattr(analysis, 'koreksi_dan_penyempurnaan') and analysis.koreksi_dan_penyempurnaan:
                all_koreksi.append(analysis.koreksi_dan_penyempurnaan)
            if hasattr(analysis, 'kekuatan_utama') and analysis.kekuatan_utama:
                all_kekuatan.extend(analysis.kekuatan_utama)
            if hasattr(analysis, 'area_perbaikan') and analysis.area_perbaikan:
                all_perbaikan.extend(analysis.area_perbaikan)
        
        # Buat AnalisisCV baru dengan hasil yang sudah digabungkan
        merged = AnalisisCV(
            koreksi_dan_penyempurnaan=base.koreksi_dan_penyempurnaan if all_koreksi else {},
            kekuatan_utama=list(dict.fromkeys(all_kekuatan)) if all_kekuatan else ["Tidak ada kekuatan utama yang teridentifikasi"],
            area_perbaikan=list(dict.fromkeys(all_perbaikan)) if all_perbaikan else ["Tidak ada area perbaikan yang teridentifikasi"],
            top_5_posisi=job_match_objects,
        )
        
        logger.info("Hasil penggabungan analisis selesai")
        return merged

    def _analyze_competitively(self, raw_cv_text: str, initial_parsed_data: Dict[str, Any]) -> Optional["AnalisisCV"]:
        logger.info("🏁 Memulai mode analisis kompetitif antara Gemini dan TogetherAI.")

        gemini_provider = next((p for p in self.llm_providers if 'gemini' in p['name'].lower()), None)
        together_provider = next((p for p in self.llm_providers if 'together' in p['name'].lower()), None)

        if not gemini_provider or not together_provider:
            logger.warning("⚠️ Tidak dapat menjalankan mode kompetitif: salah satu atau kedua provider (Gemini/TogetherAI) tidak ditemukan.")
            return None

        job_context = self._get_job_context()
        prompt_template = self._get_prompt_template()

        def run_provider(provider):
            try:
                logger.info(f"🚀 Menjalankan provider: {provider['name']}")
                chain = (
                    RunnablePassthrough.assign(job_context=lambda x: job_context)
                    | prompt_template
                    | provider['model']
                    | self.output_parser
                )
                return provider['name'], chain.invoke({
                    "cv_text": raw_cv_text, 
                    "initial_parsed_data": json.dumps(initial_parsed_data, indent=2, ensure_ascii=False),
                    "job_context": job_context
                })
            except Exception as e:
                logger.error(f"❌ Gagal saat menjalankan provider {provider['name']}: {e}", exc_info=True)
                return provider['name'], None

        results = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            futures = {executor.submit(run_provider, p): p for p in [gemini_provider, together_provider]}
            for future in concurrent.futures.as_completed(futures):
                provider_name, result = future.result()
                if result:
                    logger.info(f"✅ Sukses mendapatkan hasil dari {provider_name}")
                    results[provider_name] = result
        
        gemini_result = results.get(gemini_provider['name'])
        together_result = results.get(together_provider['name'])

        if gemini_result and together_result:
            logger.info("🤝 Kedua provider (Gemini & TogetherAI) berhasil. Membandingkan skor...")
            gemini_score = gemini_result.top_5_posisi[0].kecocokan_persen if gemini_result.top_5_posisi else 0
            together_score = together_result.top_5_posisi[0].kecocokan_persen if together_result.top_5_posisi else 0

            logger.info(f"Scores: Gemini={gemini_score}%, TogetherAI={together_score}%")
            if gemini_score >= together_score:
                logger.info("🏆 Gemini menang atau skor sama. Menggunakan hasil Gemini.")
                return gemini_result
            else:
                logger.info("🏆 TogetherAI menang. Menggunakan hasil TogetherAI.")
                return together_result
        elif gemini_result:
            logger.info("✅ Hanya Gemini yang berhasil. Menggunakan hasil Gemini.")
            return gemini_result
        elif together_result:
            logger.info("✅ Hanya TogetherAI yang berhasil. Menggunakan hasil TogetherAI.")
            return together_result
        else:
            logger.error("❌ Mode kompetitif gagal. Kedua provider tidak memberikan hasil.")
            return None

    def analyze(self, raw_cv_text: str, initial_parsed_data: Dict[str, Any]) -> "AnalisisCV":
        """
        Menganalisis dan menyempurnakan data CV menggunakan AI dengan fallback ke model alternatif.
        
        Args:
            raw_cv_text: Teks mentah hasil ekstraksi OCR dari CV
            initial_parsed_data: Hasil parsing awal dari sistem NLP
            
        Returns:
            Objek AnalisisCV yang berisi hasil analisis dan penyempurnaan
        """
        if not self.llm_providers:
            error_msg = "Tidak ada penyedia layanan AI yang tersedia. Periksa konfigurasi API key."
            logger.error(error_msg)
            return self._create_error_response(error_msg)
        
        try:
            # --- LOGIKA BARU: Analisis Kompetitif ---
            try:
                competitive_result = self._analyze_competitively(raw_cv_text, initial_parsed_data)
                if competitive_result:
                    logger.info("✅ Sukses dengan mode analisis kompetitif.")
                    # Pastikan persentase dinormalisasi sebelum dikembalikan
                    if competitive_result.top_5_posisi:
                        competitive_result.top_5_posisi = self._normalize_percentages(competitive_result.top_5_posisi)
                    return competitive_result
                else:
                    logger.info("🔄 Mode kompetitif gagal atau tidak tersedia, beralih ke logika fallback sekuensial.")
            except Exception as e:
                logger.error(f"🔥 Error tak terduga selama mode kompetitif: {e}", exc_info=True)
                logger.info("🔄 Beralih ke logika fallback sekuensial karena error pada mode kompetitif.")

            # --- LOGIKA LAMA: Fallback Sekuensial ---
            job_context = self._get_job_context()
            prompt = self._get_prompt_template()
            job_context = self._get_job_context()
            prompt = self._get_prompt_template()
            
            attempts = []
            last_error = None
            successes: list[dict] = []

            for provider in self.llm_providers:
                try:
                    provider_name = provider['name']
                    logger.info(f"🔍 Mencoba analisis dengan provider: {provider_name}")
                    
                    chain = (
                        prompt
                        | provider["model"]
                        | JsonOutputParser()
                    )
                    
                    start_time = time.time()
                    logger.info(f"🚀 Memulai pemrosesan dengan {provider_name}...")
                    
                    result = chain.invoke(
                        {
                            "cv_text": raw_cv_text,
                            "initial_parsed_data": json.dumps(initial_parsed_data, indent=2, ensure_ascii=False),
                            "job_context": job_context
                        },
                        config={
                            "run_name": f"analyze_cv_{provider_name}",
                            "configurable": {"max_retries": 2},
                            "timeout": 60,
                        },
                    )
                    duration = time.time() - start_time
                    logger.info(f"✅ Berhasil memproses dengan {provider_name} dalam {duration:.2f} detik")

                    if not isinstance(result, dict):
                        raise ValueError("Format respons tidak valid")

                    if "top_5_posisi" in result and result["top_5_posisi"]:
                        result["top_5_posisi"] = self._normalize_percentages(result["top_5_posisi"])

                    analysis_obj = AnalisisCV(**result)
                    successes.append({"provider": provider_name, "analysis": analysis_obj})
                    logger.info("🎯 Analisis sukses ditambahkan dari %s", provider_name)

                    provider_roots = {s["provider"].split("-")[0].lower() for s in successes}
                    if len(provider_roots) >= 2:
                        logger.info("✅ Sudah mengumpulkan minimal 2 provider berbeda, hentikan iterasi.")
                        break

                except Exception as e:
                    error_type = type(e).__name__
                    error_msg = str(e)
                    last_error = f"{error_type}: {error_msg}"
                    logger.error("❌ Gagal memproses dengan %s (%s): %s", provider.get('name', 'N/A'), error_type, error_msg)
                    logger.debug("Traceback untuk %s:", provider.get('name', 'N/A'), exc_info=True)
                    attempts.append({
                        "provider": provider.get('name', 'N/A'),
                        "error": error_type,
                        "message": error_msg,
                        "success": False,
                    })
                    time.sleep(1)
                    continue
            
            if successes:
                if len(successes) == 1:
                    logger.info("✅ Hanya satu provider sukses (%s). Menggunakan hasil tersebut.", successes[0]['provider'])
                    return successes[0]['analysis']
                else:
                    logger.info("🔀 %s provider sukses. Menggabungkan hasil...", len(successes))
                    merged = self._merge_analyses([s['analysis'] for s in successes])
                    return merged

            error_details = {
                "message": "Semua provider AI gagal memproses permintaan",
                "last_error": last_error,
                "attempts": attempts
            }
            logger.error(f"❌ Semua provider gagal. Detail: {json.dumps(error_details, indent=2)}")
            return self._create_error_response(
                "Gagal memproses CV. Silakan coba lagi nanti atau hubungi dukungan teknis.",
                details=error_details
            )
            
        except Exception as e:
            # Tangani error yang tidak terduga
            error_msg = f"Terjadi kesalahan tak terduga: {str(e)}"
            logger.error("🔥 " + error_msg, exc_info=True)
            
            return self._create_error_response(
                "Terjadi kesalahan internal saat memproses CV.",
                details={"error": type(e).__name__, "message": str(e)}
            )