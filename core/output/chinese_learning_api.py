# chinese_learning_api.py

from fastapi import FastAPI, HTTPException, Body
from pydantic import BaseModel, Field
from typing import List, Dict, Optional

app = FastAPI(
    title="Chinese Learning Research API",
    description="API for researchers to query Chinese language data, including word information, sentence analysis, and HSK level data. This API provides mock data and simplified NLP functionalities for demonstration purposes.",
    version="1.0.0"
)

# --- Dummy Data (for demonstration purposes) ---
# In a real application, this would come from a robust database, external NLP APIs (e.g., Baidu NLP, Google Cloud NLP),
# or a comprehensive local NLP library (e.g., Jieba, HanLP, spaCy with Chinese models).
# The data here is simplified to illustrate functionality.
DUMMY_WORD_DATA = {
    "你好": {
        "pinyin": "nǐ hǎo",
        "definition": "hello; hi",
        "hsk_level": 1,
        "examples": [
            {"sentence": "你好吗？", "translation": "How are you?"},
            {"sentence": "老师你好！", "translation": "Hello teacher!"}
        ],
        "components": ["你", "好"] # Simplified component breakdown
    },
    "学习": {
        "pinyin": "xué xí",
        "definition": "to learn; to study",
        "hsk_level": 1,
        "examples": [
            {"sentence": "我喜欢学习汉语。", "translation": "I like to study Chinese."},
            {"sentence": "学习很重要。", "translation": "Learning is very important."}
        ],
        "components": ["学", "习"]
    },
    "汉语": {
        "pinyin": "hàn yǔ",
        "definition": "Chinese language",
        "hsk_level": 1,
        "examples": [
            {"sentence": "你会说汉语吗？", "translation": "Can you speak Chinese?"},
            {"sentence": "汉语很难。", "translation": "Chinese is difficult."}
        ],
        "components": ["汉", "语"]
    },
    "我": {
        "pinyin": "wǒ",
        "definition": "I; me",
        "hsk_level": 1,
        "examples": [
            {"sentence": "我爱你。", "translation": "I love you."},
            {"sentence": "我是学生。", "translation": "I am a student."}
        ],
        "components": ["我"]
    },
    "喜欢": {
        "pinyin": "xǐ huān",
        "definition": "to like; to prefer",
        "hsk_level": 2,
        "examples": [
            {"sentence": "我喜欢吃苹果。", "translation": "I like to eat apples."},
            {"sentence": "你喜欢什么？", "translation": "What do you like?"}
        ],
        "components": ["喜", "欢"]
    },
    "发展": {
        "pinyin": "fā zhǎn",
        "definition": "to develop; development",
        "hsk_level": 4,
        "examples": [
            {"sentence": "经济发展很快。", "translation": "Economic development is fast."},
            {"sentence": "我们需要发展新技术。", "translation": "We need to develop new technologies."}
        ],
        "components": ["发", "展"]
    },
    "人工智能": {
        "pinyin": "rén gōng zhì néng",
        "definition": "artificial intelligence (AI)",
        "hsk_level": 6,
        "examples": [
            {"sentence": "人工智能正在改变世界。", "translation": "AI is changing the world."},
            {"sentence": "研究人工智能。", "translation": "Research artificial intelligence."}
        ],
        "components": ["人", "工", "智", "能"]
    }
}

DUMMY_HSK_WORDS = {
    1: ["你好", "学习", "汉语", "是", "不", "我", "你", "他", "她", "我们", "他们", "她们", "爱", "爸爸", "妈妈", "朋友", "医生", "老师", "学生", "再见"],
    2: ["谢谢", "不客气", "对不起", "没关系", "请", "问", "叫", "名字", "什么", "哪", "谁", "多少", "几", "这", "那", "有", "没有", "在", "和", "也", "喜欢"],
    3: ["想", "要", "能", "会", "可以", "吃", "喝", "去", "来", "看", "听", "说", "读", "写", "买", "卖", "坐", "站", "走"],
    4: ["发展", "经济", "文化", "历史", "国家", "城市", "农村", "生活", "工作", "教育", "大学", "中学", "小学", "医院", "银行", "商店", "饭店", "出租车", "飞机"],
    5: ["研究", "科学", "技术", "创新", "进步", "成功", "失败", "经验", "知识", "能力", "机会", "挑战", "合作", "交流", "沟通", "理解", "尊重", "信任", "责任", "态度"],
    6: ["人工智能", "大数据", "云计算", "区块链", "虚拟现实", "增强现实", "物联网", "机器人", "自动化", "数字化", "全球化", "可持续发展", "环境保护", "气候变化", "生物多样性", "基因编辑", "太空探索", "量子计算", "神经科学", "心理学"]
}

# --- Pydantic Models ---

class ExampleSentence(BaseModel):
    """Model for an example sentence and its translation."""
    sentence: str = Field(..., example="我喜欢学习汉语。")
    translation: str = Field(..., example="I like to study Chinese.")

class WordInfoResponse(BaseModel):
    """Response model for detailed information about a Chinese word."""
    word: str = Field(..., example="学习")
    pinyin: str = Field(..., example="xué xí", description="Pinyin with tone marks (numbered or diacritics).")
    definition: str = Field(..., example="to learn; to study")
    hsk_level: Optional[int] = Field(None, example=1, description="HSK level of the word, if available (1-6).")
    examples: List[ExampleSentence] = Field([], description="List of example sentences with translations.")
    components: List[str] = Field([], description="Simplified breakdown of the word into its constituent characters/components. Note: This is a basic representation, not a full radical/stroke analysis.")

class WordAnalysis(BaseModel):
    """Model for a single word's analysis within a sentence."""
    word: str = Field(..., example="学习")
    pinyin: str = Field(..., example="xué xí")
    hsk_level: Optional[int] = Field(None, example=1, description="HSK level of the word, if available.")

class SentenceAnalysisRequest(BaseModel):
    """Request model for analyzing a Chinese sentence."""
    sentence: str = Field(..., example="我喜欢学习汉语。", min_length=1, description="The Chinese sentence to be analyzed.")

class SentenceAnalysisResponse(BaseModel):
    """Response model for the analysis of a Chinese sentence."""
    original_sentence: str = Field(..., example="我喜欢学习汉语。")
    tokenized_words: List[WordAnalysis] = Field(..., description="List of analyzed words (tokens) in the sentence.")
    full_pinyin: str = Field(..., example="wǒ xǐ huān xué xí hàn yǔ.", description="Full pinyin transcription of the sentence.")
    estimated_hsk_level: Optional[int] = Field(None, description="Estimated overall HSK level of the sentence based on the highest HSK level word found. Returns None if no HSK words are found.")

class HSKWordsResponse(BaseModel):
    """Response model for a list of words at a specific HSK level."""
    hsk_level: int = Field(..., example=1)
    words: List[str] = Field(..., description="List of Chinese words for the specified HSK level.")

# --- Helper Functions (Simulating NLP/Dictionary Lookups) ---

def get_word_details(word: str) -> Optional[Dict]:
    """Retrieves details for a given word from dummy data."""
    return DUMMY_WORD_DATA.get(word)

def tokenize_sentence(sentence: str) -> List[str]:
    """
    A very basic sentence tokenizer for demonstration.
    In a real scenario, this would use a robust Chinese word segmentation library
    like `jieba`, `pkuseg`, `HanLP`, or `spaCy` with a Chinese model.
    This mock implementation attempts to find the longest known words first.
    """
    tokens = []
    i = 0
    while i < len(sentence):
        found_word = False
        # Try to find longest matching word from our dummy data
        # Iterate from longest possible substring to shortest (single character)
        for length in range(min(len(sentence) - i, 4), 0, -1): # Max length 4 for efficiency in mock
            sub = sentence[i : i + length]
            if sub in DUMMY_WORD_DATA:
                tokens.append(sub)
                i += length
                found_word = True
                break
        if not found_word:
            # If no known multi-character word found, treat single character as a token
            tokens.append(sentence[i])
            i += 1
    return tokens

def estimate_sentence_hsk_level(words: List[WordAnalysis]) -> Optional[int]:
    """
    Estimates the HSK level of a sentence based on the highest HSK level
    of any word found within it.
    """
    if not words:
        return None
    
    max_hsk = 0
    found_hsk_word = False
    for word_analysis in words:
        if word_analysis.hsk_level is not None:
            max_hsk = max(max_hsk, word_analysis.hsk_level)
            found_hsk_word = True
    
    return max_hsk if found_hsk_word else None

# --- API Endpoints ---

@app.get("/", summary="Health Check")
def read_root():
    """
    A simple health check endpoint to ensure the API is running.
    """
    return {"message": "Chinese Learning Research API is running!", "status": "healthy"}

@app.post("/word_info", response_model=WordInfoResponse, summary="Get Detailed Word Information")
async def get_word_information(
    word_query: Dict[str, str] = Body(..., example={"word": "学习"}, description="JSON object containing the Chinese word to query.")
):
    """
    Retrieves detailed information for a given Chinese word, including pinyin,
    definition, HSK level, example sentences, and character components.

    This endpoint is crucial for researchers studying vocabulary acquisition,
    character structure, or creating learning materials.
    """
    word = word_query.get("word")
    if not word:
        raise HTTPException(status_code=400, detail="The 'word' field is required in the request body.")

    word_details = get_word_details(word)
    if not word_details:
        raise HTTPException(status_code=404, detail=f"Word '{word}' not found in the dictionary. Please try another word.")

    return WordInfoResponse(
        word=word,
        pinyin=word_details.get("pinyin", ""),
        definition=word_details.get("definition", ""),
        hsk_level=word_details.get("hsk_level"),
        examples=[ExampleSentence(**ex) for ex in word_details.get("examples", [])],
        components=word_details.get("components", [])
    )

@app.post("/sentence_analysis", response_model=SentenceAnalysisResponse, summary="Analyze Chinese Sentence")
async def analyze_chinese_sentence(request: SentenceAnalysisRequest):
    """
    Analyzes a Chinese sentence, breaking it down into words (tokenization),
    providing pinyin for each word, and estimating the overall HSK level of the sentence.

    This endpoint is valuable for researchers analyzing text difficulty,
    sentence structure, or developing automated grading systems.
    """
    sentence = request.sentence
    
    # Tokenize the sentence using the simplified mock function
    tokenized_words_str = tokenize_sentence(sentence)
    
    analyzed_words: List[WordAnalysis] = []
    full_pinyin_parts: List[str] = []

    for word_str in tokenized_words_str:
        details = get_word_details(word_str)
        pinyin = details.get("pinyin", "") if details else ""
        hsk_level = details.get("hsk_level") if details else None
        
        analyzed_words.append(WordAnalysis(word=word_str, pinyin=pinyin, hsk_level=hsk_level))
        
        # Build full pinyin for the sentence
        if pinyin:
            full_pinyin_parts.append(pinyin)
        else:
            # If no pinyin for a multi-character word, try to get pinyin for individual characters
            char_pinyins = []
            for char in word_str:
                char_details = get_word_details(char) # Try to look up single characters
                if char_details and char_details.get("pinyin"):
                    char_pinyins.append(char_details["pinyin"])
                else:
                    char_pinyins.append("?") # Placeholder for unknown pinyin
            full_pinyin_parts.append(" ".join(char_pinyins))


    full_pinyin = " ".join(full_pinyin_parts).strip()
    estimated_hsk = estimate_sentence_hsk_level(analyzed_words)

    return SentenceAnalysisResponse(
        original_sentence=sentence,
        tokenized_words=analyzed_words,
        full_pinyin=full_pinyin,
        estimated_hsk_level=estimated_hsk
    )

@app.get("/hsk_words/{level}", response_model=HSKWordsResponse, summary="Get HSK Words by Level")
async def get_hsk_words_by_level(
    level: int = Field(..., ge=1, le=6, description="HSK level (1-6) to retrieve words for.")
):
    """
    Retrieves a list of Chinese words corresponding to a specific HSK level.

    This endpoint is useful for researchers creating HSK-level specific tests,
    vocabulary lists, or analyzing the distribution of HSK words in texts.

    **Path Parameter Example:**
    `/hsk_words/3`
    """
    if level not in DUMMY_HSK_WORDS:
        raise HTTPException(status_code=404, detail=f"HSK level {level} not found. Available levels are 1-6.")
    
    words = DUMMY_HSK_WORDS[level]
    return HSKWordsResponse(hsk_level=level, words=words)

# To run this API locally:
# 1. Save the code above as `chinese_learning_api.py`.
# 2. Install FastAPI and Uvicorn: `pip install fastapi "uvicorn[standard]"`.
# 3. Run from your terminal: `uvicorn chinese_learning_api:app --reload`.
# 4. Access the interactive API documentation (Swagger UI) at `http://127.0.0.1:8000/docs`.
#    Or the alternative ReDoc documentation at `http://127.0.0.1:8000/redoc`.