from typing import Annotated, Literal
from collections import Counter
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')
class TranslateInput(Strict):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    dialect: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] = 'auto'
    level: Literal['مباشر','محسّن','بليغ'] = 'مباشر'
class Change(Strict):
    original: Short
    replacement: Short
    reason: Short
class Translation(Strict):
    original: Text
    fusha: Text
    detected_dialect: Short
    confidence: float = Field(ge=0,le=1)
    explanation: Text
    changes: list[Change] = Field(max_length=30)
    learning_note: Short
class LearningInput(Strict):
    dialect: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] = 'الإماراتية'
    level: Literal['مبتدئ','متوسط','متقدم'] = 'مبتدئ'
class GameInput(LearningInput):
    kind: Literal['match','order','hunt'] = 'match'
class Question(Strict):
    question: Short
    choices: list[Short] = Field(min_length=3,max_length=5)
    correct_answer: Short
    explanation: Text
    @model_validator(mode='after')
    def consistent(self):
        if len(set(self.choices)) != len(self.choices) or self.correct_answer not in self.choices:
            raise ValueError('Unique choices must include correct_answer')
        return self
class Quiz(Strict):
    questions: list[Question] = Field(min_length=5,max_length=5)
    @model_validator(mode='after')
    def unique_questions(self):
        if len({q.question for q in self.questions}) != len(self.questions):
            raise ValueError('Quiz questions must be distinct')
        return self
class Match(Question):
    pass
class Order(Strict):
    question: Short
    words: list[Short] = Field(min_length=3,max_length=14)
    correct_answer: Short
    explanation: Text
    @model_validator(mode='after')
    def consistent(self):
        if Counter(self.words) != Counter(self.correct_answer.split()):
            raise ValueError('Words must exactly reconstruct correct_answer')
        return self
class Hunt(Strict):
    question: Short
    words: list[Short] = Field(min_length=3,max_length=25)
    target_indices: list[int] = Field(min_length=1,max_length=8)
    replacements: list[Short] = Field(min_length=1,max_length=8)
    explanation: Text
    @model_validator(mode='after')
    def consistent(self):
        if (len(set(self.target_indices)) != len(self.target_indices) or
            any(i < 0 or i >= len(self.words) for i in self.target_indices) or
            len(self.replacements) != len(self.target_indices)):
            raise ValueError('Invalid targets or replacements')
        return self
WritingText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
class ExpressionInput(Strict):
    text: WritingText
    style: Literal['فصيح مباشر','فصيح مجازي','بلاغي'] = 'فصيح مباشر'
class HumorInput(Strict):
    text: WritingText
    style: Literal['خفيف ومباشر','مدرسي لطيف','ذكي وسريع'] = 'خفيف ومباشر'
class LiteratureInput(Strict):
    text: WritingText
    text_type: Literal['قصة قصيرة','خاطرة','وصف','مثل أو حكمة'] = 'خاطرة'
    tone: Literal['واضح','أدبي','أقوى تعبيرًا'] = 'أدبي'
class Criterion(Strict):
    name: Literal['سلامة اللغة','الوضوح','الترابط','ملاءمة الأسلوب']
    score: int = Field(ge=0,le=25)
    explanation: Short
class Correction(Change):
    category: Literal['إملاء','نحو','وضوح','صياغة']
class Expression(Strict):
    original: Text
    corrected: Text
    score: int = Field(ge=0,le=100)
    criteria: list[Criterion] = Field(min_length=4,max_length=4)
    level: Short
    corrections: list[Correction] = Field(max_length=20)
    dialect_words: list[Short] = Field(max_length=20)
    dialect_changes: list[Change] = Field(max_length=20)
    strengths: list[Short] = Field(min_length=1,max_length=5)
    improvements: list[Short] = Field(max_length=5)
    rhetoric: list[Short] = Field(max_length=5)
    humor_note: Annotated[str, StringConstraints(max_length=1000)]
    alternative: Annotated[str, StringConstraints(max_length=2000)]
    vocabulary: list[Change] = Field(max_length=8)
    feedback: Text
    exercise: Short
    @model_validator(mode='after')
    def rubric(self):
        expected={'سلامة اللغة','الوضوح','الترابط','ملاءمة الأسلوب'}
        if {c.name for c in self.criteria} != expected or sum(c.score for c in self.criteria)!=self.score:
            raise ValueError('All four rubric criteria must appear once and sum to the original score')
        return self
class TextUploadInput(Strict):
    filename: Annotated[str, StringConstraints(min_length=1,max_length=200)]
    content_base64: Annotated[str, StringConstraints(min_length=1,max_length=22000)]
class SaveTextInput(Strict):
    title: Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]
    result_id: Annotated[str, StringConstraints(min_length=1,max_length=100)]
class ContentInput(Strict):
    kind: Literal['humor','literature']
    topic: Annotated[str, StringConstraints(strip_whitespace=True,max_length=300)] = ''
class Content(Strict):
    title: Short
    body: Text
    explanation: Text
    vocabulary: list[Change] = Field(max_length=8)
    attribution: Short
class ChatMessage(Strict):
    role: Literal['user','assistant']
    content: Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=2000)]
class ChatInput(Strict):
    message: Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=1500)]
    history: list[ChatMessage] = Field(default_factory=list,max_length=6)
class ChatReply(Strict):
    answer: Text
    suggestions: list[Short] = Field(min_length=1,max_length=3)
class Submission(Strict):
    answers: list[str | list[int]] = Field(min_length=1,max_length=5)
class ProfileInput(Strict):
    name: Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=50)]
    bio: Annotated[str, StringConstraints(strip_whitespace=True,max_length=240)] = ''
    avatar: Literal['🌿','✒️','📚','🦉','⭐'] = '🌿'
class RewardInput(Strict):
    reward_id: Literal['avatar_owl','theme_blue','title','background','badge_star']
class EquipInput(Strict):
    reward_id: Literal['avatar_owl','theme_blue','title','background','badge_star','default']
