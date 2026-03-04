---
title: 默认模块
language_tabs:
  - shell: Shell
  - http: HTTP
  - javascript: JavaScript
  - ruby: Ruby
  - python: Python
  - php: PHP
  - java: Java
  - go: Go
toc_footers: []
includes: []
search: true
code_clipboard: true
highlight_theme: darkula
headingLevel: 2
generator: "@tarslib/widdershins v4.0.30"

---

# 默认模块

Base URLs:

# Authentication

- HTTP Authentication, scheme: bearer

# Default

<a id="opIdaiAskQuestion"></a>

## POST 智能助教问答 (基于课件RAG)

POST /v1/ai/ask

> Body 请求参数

```json
{
  "course_id": 0,
  "question": "string",
  "session_id": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|[aiAskQuestionBody](#schemaaiaskquestionbody)| 否 |none|

> 返回示例

> 200 Response

```json
{
  "answer": "string",
  "sources": [
    "string"
  ]
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» answer|string|false|none||none|
|» sources|[string]|false|none||none|

<a id="opIdteacherGenerateCourseware"></a>

## POST AI 生成章节课件 - 异步

POST /v1/ai/generate-courseware

> Body 请求参数

```json
{
  "chapter_id": 0,
  "requirements": "string",
  "session_id": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|[teacherGenerateCoursewareBody](#schemateachergeneratecoursewarebody)| 否 |none|

> 返回示例

> 200 Response

```json
{
  "task_id": "string"
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» task_id|string|false|none||none|

<a id="opIdteacherGenerateCourseOutline"></a>

## POST AI 生成课件大纲 - 异步

POST /v1/ai/generate-outline

> Body 请求参数

```json
{
  "course_id": 0,
  "requirements": "string",
  "topic": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» course_id|body|integer| 是 |none|
|» requirements|body|string| 否 |none|
|» topic|body|string| 是 |none|

> 返回示例

> 200 Response

```json
{
  "task_id": "string"
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» task_id|string|false|none||none|

<a id="opIdteacherGenerateQuestions"></a>

## POST AI 智能出题 (基于知识点) - 异步

POST /v1/ai/generate-questions

> Body 请求参数

```json
{
  "count": 0,
  "course_id": 0,
  "difficulty": "1",
  "knowledge_points": "string",
  "type": "1"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» count|body|integer| 是 |none|
|» course_id|body|integer| 是 |none|
|» difficulty|body|integer| 是 |none|
|» knowledge_points|body|string| 是 |none|
|» type|body|integer| 是 |none|

#### 枚举值

|属性|值|
|---|---|
|» difficulty|1|
|» difficulty|2|
|» difficulty|3|
|» type|1|
|» type|2|
|» type|3|
|» type|4|
|» type|5|

> 返回示例

> 200 Response

```json
{
  "task_id": "string"
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» task_id|string|false|none||none|

<a id="opIdteacherGetAiTaskStatus"></a>

## GET 查询 AI 异步生成任务状态

GET /v1/ai/task/status/{task_id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|task_id|path|string| 是 |none|

> 返回示例

> 200 Response

```json
{
  "message": "string",
  "result": "string",
  "status": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» message|string|false|none||失败信息|
|» result|string|false|none||成功后的结果(JSON序列化或Markdown)|
|» status|integer|false|none||0:生成中 1:完成 2:失败|

<a id="opIdexamRecordGetUserAnswers"></a>

## GET 获取答题明细

GET /v1/exam-record/answers/{record_id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|record_id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "list": [
    {
      "ai_comment": "string",
      "ai_status": 0,
      "is_correct": 0,
      "question_id": 0,
      "score": "string",
      "user_answer": "string"
    }
  ]
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» list|[object]|false|none||none|
|»» ai_comment|string|true|none||none|
|»» ai_status|integer|true|none||none|
|»» is_correct|integer|true|none||none|
|»» question_id|integer|true|none||none|
|»» score|string|true|none||none|
|»» user_answer|string|true|none||none|

<a id="opIdexamRecordGetExamResult"></a>

## GET 获取考试结果

GET /v1/exam-record/result/{record_id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|record_id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "exam_id": 0,
  "score": "string",
  "status": 0,
  "submit_time": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» exam_id|integer|false|none||none|
|» score|string|false|none||none|
|» status|integer|false|none||none|
|» submit_time|integer|false|none||none|

<a id="opIdexamRecordSaveAnswerSnapshot"></a>

## POST 考试过程心跳与答案快照同步

POST /v1/exam-record/snapshot

> Body 请求参数

```json
{
  "answers": [
    {
      "answer": "string",
      "question_id": 0
    }
  ],
  "record_id": 0
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» answers|body|[object]| 是 |none|
|»» answer|body|string| 是 |none|
|»» question_id|body|integer| 是 |none|
|» record_id|body|integer| 是 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdexamRecordStartExam"></a>

## POST 开始考试

POST /v1/exam-record/start

> Body 请求参数

```json
{
  "exam_id": 0
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» exam_id|body|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "record_id": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» record_id|integer|false|none||none|

<a id="opIdexamRecordSubmitExam"></a>

## POST 提交答卷

POST /v1/exam-record/submit

> Body 请求参数

```json
{
  "answers": [
    {
      "answer": "string",
      "question_id": 0
    }
  ],
  "exam_id": 0,
  "record_id": 0
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» answers|body|[object]| 是 |none|
|»» answer|body|string| 是 |none|
|»» question_id|body|integer| 是 |none|
|» exam_id|body|integer| 是 |none|
|» record_id|body|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "success": true
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» success|boolean|false|none||none|

<a id="opIdteacherCreateExam"></a>

## POST 创建试卷(教师)

POST /v1/exam/create

> Body 请求参数

```json
{
  "course_id": 0,
  "duration": 0,
  "end_time": 0,
  "exam_type": "1",
  "pass_score": "string",
  "rule_json": "string",
  "start_time": 0,
  "title": "string",
  "total_score": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» course_id|body|integer| 是 |none|
|» duration|body|integer| 是 |none|
|» end_time|body|integer| 是 |none|
|» exam_type|body|integer| 是 |1:固定 2:随机|
|» pass_score|body|string| 是 |none|
|» rule_json|body|string| 否 |随机组卷规则JSON|
|» start_time|body|integer| 是 |none|
|» title|body|string| 是 |none|
|» total_score|body|string| 是 |none|

#### 枚举值

|属性|值|
|---|---|
|» exam_type|1|
|» exam_type|2|

> 返回示例

> 200 Response

```json
{
  "id": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» id|integer|false|none||none|

<a id="opIdteacherDeleteExam"></a>

## DELETE 删除试卷(教师)

DELETE /v1/exam/delete/{id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdexamExamDetail"></a>

## GET 试卷详情

GET /v1/exam/detail/{id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "exam": {
    "course_id": 0,
    "create_time": 0,
    "duration": 0,
    "end_time": 0,
    "exam_type": 0,
    "id": 0,
    "pass_score": "string",
    "start_time": 0,
    "status": 0,
    "title": "string",
    "total_score": "string"
  },
  "questions": [
    {
      "question": {
        "analysis": "string",
        "answer": "string",
        "content": "string",
        "course_id": 0,
        "create_time": 0,
        "difficulty": 0,
        "id": 0,
        "knowledge_points": "string",
        "score": "string",
        "type": 0
      },
      "question_id": 0,
      "score": "string",
      "sort": 0
    }
  ]
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» exam|object|false|none||none|
|»» course_id|integer|true|none||none|
|»» create_time|integer|true|none||none|
|»» duration|integer|true|none||none|
|»» end_time|integer|true|none||none|
|»» exam_type|integer|true|none||1:固定 2:随机|
|»» id|integer|true|none||none|
|»» pass_score|string|true|none||none|
|»» start_time|integer|true|none||none|
|»» status|integer|true|none||none|
|»» title|string|true|none||none|
|»» total_score|string|true|none||none|
|» questions|[object]|false|none||none|
|»» question|object|true|none||none|
|»»» analysis|string|true|none||none|
|»»» answer|string|true|none||none|
|»»» content|string|true|none||none|
|»»» course_id|integer|true|none||none|
|»»» create_time|integer|true|none||none|
|»»» difficulty|integer|true|none||none|
|»»» id|integer|true|none||none|
|»»» knowledge_points|string|true|none||none|
|»»» score|string|true|none||none|
|»»» type|integer|true|none||none|
|»» question_id|integer|true|none||none|
|»» score|string|true|none||none|
|»» sort|integer|true|none||none|

<a id="opIdexamExamList"></a>

## GET 试卷列表

GET /v1/exam/list

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|course_id|query|integer| 是 |none|
|page|query|integer| 是 |none|
|size|query|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "list": [
    {
      "course_id": 0,
      "create_time": 0,
      "duration": 0,
      "end_time": 0,
      "exam_type": 0,
      "id": 0,
      "pass_score": "string",
      "start_time": 0,
      "status": 0,
      "title": "string",
      "total_score": "string"
    }
  ],
  "total": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» list|[object]|false|none||none|
|»» course_id|integer|true|none||none|
|»» create_time|integer|true|none||none|
|»» duration|integer|true|none||none|
|»» end_time|integer|true|none||none|
|»» exam_type|integer|true|none||1:固定 2:随机|
|»» id|integer|true|none||none|
|»» pass_score|string|true|none||none|
|»» start_time|integer|true|none||none|
|»» status|integer|true|none||none|
|»» title|string|true|none||none|
|»» total_score|string|true|none||none|
|» total|integer|false|none||none|

<a id="opIdteacherAddExamQuestion"></a>

## POST 添加题目到试卷

POST /v1/exam/question/add

> Body 请求参数

```json
{
  "exam_id": 0,
  "question_id": 0,
  "score": "string",
  "sort": 0
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» exam_id|body|integer| 是 |none|
|» question_id|body|integer| 是 |none|
|» score|body|string| 是 |none|
|» sort|body|integer| 否 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdteacherRemoveExamQuestion"></a>

## POST 从试卷移除题目

POST /v1/exam/question/remove

> Body 请求参数

```json
{
  "exam_id": 0,
  "question_id": 0
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» exam_id|body|integer| 是 |none|
|» question_id|body|integer| 是 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdteacherUpdateExam"></a>

## PUT 更新试卷(教师)

PUT /v1/exam/update/{id}

> Body 请求参数

```json
{
  "duration": 0,
  "end_time": 0,
  "pass_score": "string",
  "start_time": 0,
  "status": 0,
  "title": "string",
  "total_score": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|
|body|body|object| 否 |none|
|» duration|body|integer| 否 |none|
|» end_time|body|integer| 否 |none|
|» pass_score|body|string| 否 |none|
|» start_time|body|integer| 否 |none|
|» status|body|integer| 否 |none|
|» title|body|string| 否 |none|
|» total_score|body|string| 否 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdteacherCreateQuestion"></a>

## POST 创建题目(教师)

POST /v1/question/create

> Body 请求参数

```json
{
  "analysis": "string",
  "answer": "string",
  "content": "string",
  "course_id": 0,
  "difficulty": "1",
  "knowledge_points": "string",
  "score": "string",
  "type": "1"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» analysis|body|string| 否 |none|
|» answer|body|string| 是 |none|
|» content|body|string| 是 |none|
|» course_id|body|integer| 是 |none|
|» difficulty|body|integer| 是 |1:简单 2:中等 3:困难|
|» knowledge_points|body|string| 否 |none|
|» score|body|string| 是 |none|
|» type|body|integer| 是 |1:单选 2:多选 3:判断 4:填空 5:简答|

#### 枚举值

|属性|值|
|---|---|
|» difficulty|1|
|» difficulty|2|
|» difficulty|3|
|» type|1|
|» type|2|
|» type|3|
|» type|4|
|» type|5|

> 返回示例

> 200 Response

```json
{
  "id": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» id|integer|false|none||none|

<a id="opIdteacherDeleteQuestion"></a>

## DELETE 删除题目(教师)

DELETE /v1/question/delete/{id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdquestionQuestionDetail"></a>

## GET 题目详情

GET /v1/question/detail/{id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "question": {
    "analysis": "string",
    "answer": "string",
    "content": "string",
    "course_id": 0,
    "create_time": 0,
    "difficulty": 0,
    "id": 0,
    "knowledge_points": "string",
    "score": "string",
    "type": 0
  }
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» question|object|false|none||none|
|»» analysis|string|true|none||none|
|»» answer|string|true|none||none|
|»» content|string|true|none||none|
|»» course_id|integer|true|none||none|
|»» create_time|integer|true|none||none|
|»» difficulty|integer|true|none||none|
|»» id|integer|true|none||none|
|»» knowledge_points|string|true|none||none|
|»» score|string|true|none||none|
|»» type|integer|true|none||none|

<a id="opIdquestionQuestionList"></a>

## GET 题目列表

GET /v1/question/list

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|course_id|query|integer| 是 |none|
|type|query|integer| 否 |none|
|difficulty|query|integer| 否 |none|
|page|query|integer| 是 |none|
|size|query|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "list": [
    {
      "analysis": "string",
      "answer": "string",
      "content": "string",
      "course_id": 0,
      "create_time": 0,
      "difficulty": 0,
      "id": 0,
      "knowledge_points": "string",
      "score": "string",
      "type": 0
    }
  ],
  "total": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» list|[object]|false|none||none|
|»» analysis|string|true|none||none|
|»» answer|string|true|none||none|
|»» content|string|true|none||none|
|»» course_id|integer|true|none||none|
|»» create_time|integer|true|none||none|
|»» difficulty|integer|true|none||none|
|»» id|integer|true|none||none|
|»» knowledge_points|string|true|none||none|
|»» score|string|true|none||none|
|»» type|integer|true|none||none|
|» total|integer|false|none||none|

<a id="opIdteacherUpdateQuestion"></a>

## PUT 更新题目(教师)

PUT /v1/question/update/{id}

> Body 请求参数

```json
{
  "analysis": "string",
  "answer": "string",
  "content": "string",
  "difficulty": "1",
  "knowledge_points": "string",
  "score": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|
|body|body|object| 否 |none|
|» analysis|body|string| 否 |none|
|» answer|body|string| 否 |none|
|» content|body|string| 否 |none|
|» difficulty|body|integer| 否 |none|
|» knowledge_points|body|string| 否 |none|
|» score|body|string| 否 |none|

#### 枚举值

|属性|值|
|---|---|
|» difficulty|1|
|» difficulty|2|
|» difficulty|3|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdresourceGetUploadToken"></a>

## GET 获取 OSS/MinIO 直传签名

GET /v1/resource/upload-token

> 返回示例

> 200 Response

```json
{
  "access_key_id": "string",
  "dir": "string",
  "host": "string",
  "policy": "string",
  "signature": "string"
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» access_key_id|string|false|none||none|
|» dir|string|false|none||none|
|» host|string|false|none||none|
|» policy|string|false|none||none|
|» signature|string|false|none||none|

<a id="opIduserUserInfo"></a>

## GET 获取当前用户信息

GET /v1/user/info

> 返回示例

> 200 Response

```json
{
  "avatar": "string",
  "email": "string",
  "nickname": "string",
  "role": 0,
  "user_id": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» avatar|string|false|none||none|
|» email|string|false|none||none|
|» nickname|string|false|none||none|
|» role|integer|false|none||none|
|» user_id|integer|false|none||none|

<a id="opIduserUpdateUserInfo"></a>

## PUT 编辑个人信息

PUT /v1/user/info

> Body 请求参数

```json
{
  "avatar": "string",
  "nickname": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» avatar|body|string| 否 |none|
|» nickname|body|string| 否 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIduserLogin"></a>

## POST 用户登录

POST /v1/user/login

> Body 请求参数

```json
{
  "email": "string",
  "password": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» email|body|string| 是 |none|
|» password|body|string| 是 |none|

> 返回示例

> 200 Response

```json
{
  "role": 0,
  "token": "string",
  "user_id": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» role|integer|false|none||none|
|» token|string|false|none||none|
|» user_id|integer|false|none||none|

<a id="opIduserRegister"></a>

## POST 用户注册

POST /v1/user/register

> Body 请求参数

```json
{
  "code": "string",
  "email": "string",
  "password": "string",
  "role": "1"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» code|body|string| 是 |none|
|» email|body|string| 是 |none|
|» password|body|string| 是 |none|
|» role|body|integer| 是 |1:学生 2:教师|

#### 枚举值

|属性|值|
|---|---|
|» role|1|
|» role|2|

> 返回示例

> 200 Response

```json
{
  "token": "string",
  "user_id": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» token|string|false|none||none|
|» user_id|integer|false|none||none|

<a id="opIduserSendVerifyCode"></a>

## POST 发送验证码

POST /v1/user/verify-code

> Body 请求参数

```json
{
  "email": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» email|body|string| 是 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

## POST 上传

POST /teaching-bucket

> Body 请求参数

```yaml
key: uploads/2026-03-04/test_fixed.png
bucket: teaching-bucket
x-amz-algorithm: AWS4-HMAC-SHA256
x-amz-credential: pdAgyWfh1q8WVG3uE1OE/20260304/us-east-1/s3/aws4_request
x-amz-date: 20260304T055747Z
policy: eyJleHBpcmF0aW9uIjoiMjAyNi0wMy0wNFQwNjo1Nzo0Ny4wMTZaIiwiY29uZGl0aW9ucyI6W1siZXEiLCIkYnVja2V0IiwidGVhY2hpbmctYnVja2V0Il0sWyJzdGFydHMtd2l0aCIsIiRrZXkiLCJ1cGxvYWRzLzIwMjYtMDMtMDQvIl0sWyJlcSIsIiR4LWFtei1kYXRlIiwiMjAyNjAzMDRUMDU1NzQ3WiJdLFsiZXEiLCIkeC1hbXotYWxnb3JpdGhtIiwiQVdTNC1ITUFDLVNIQTI1NiJdLFsiZXEiLCIkeC1hbXotY3JlZGVudGlhbCIsInBkQWd5V2ZoMXE4V1ZHM3VFMU9FLzIwMjYwMzA0L3VzLWVhc3QtMS9zMy9hd3M0X3JlcXVlc3QiXV19
x-amz-signature: c08012cfd48a7e1b9363f803498869b4c7279d22ef05bac891e01cfca8c1c5e5
file: file:///Users/ivansnow02/Downloads/ebde6049d1be3373b19e6a1b7ffaa9786968502ab226c6.21962616.png

```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» key|body|string| 是 |none|
|» bucket|body|string| 是 |none|
|» x-amz-algorithm|body|string| 是 |none|
|» x-amz-credential|body|string| 是 |none|
|» x-amz-date|body|string| 是 |none|
|» policy|body|string| 是 |none|
|» x-amz-signature|body|string| 是 |none|
|» file|body|string(binary)| 是 |none|

> 返回示例

> 204 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|204|[No Content](https://tools.ietf.org/html/rfc7231#section-6.3.5)|none|Inline|

### 返回数据结构

<a id="opIdaiAskQuestionStream"></a>

## GET 智能助教流式问答 SSE

GET /v1/ai/ask/stream

> Body 请求参数

```json
{
  "course_id": 0,
  "question": "string",
  "session_id": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|[aiAskQuestionBody](#schemaaiaskquestionbody)| 否 |none|

> 返回示例

> 200 Response

```json
{
  "delta": "string",
  "finished": true,
  "session_id": "string",
  "sources": [
    "string"
  ]
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» delta|string|false|none||none|
|» finished|boolean|false|none||none|
|» session_id|string|false|none||首帧返回，客户端保存用于后续多轮|
|» sources|[string]|false|none||none|

<a id="opIdteacherGenerateCoursewareStream"></a>

## POST AI 课件流式生成 SSE

POST /v1/ai/generate-courseware-stream

> Body 请求参数

```json
{
  "chapter_id": 0,
  "requirements": "string",
  "session_id": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|[teacherGenerateCoursewareBody](#schemateachergeneratecoursewarebody)| 否 |none|

> 返回示例

> 200 Response

```json
{
  "delta": "string",
  "finished": true,
  "session_id": "string"
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» delta|string|false|none||none|
|» finished|boolean|false|none||none|
|» session_id|string|false|none||首帧返回，客户端保存用于后续多轮|

<a id="opIdteacherCreateChapter"></a>

## POST 创建章节

POST /v1/chapter/create

> Body 请求参数

```json
{
  "course_id": 0,
  "sort": 0,
  "title": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» course_id|body|integer| 是 |none|
|» sort|body|integer| 否 |none|
|» title|body|string| 是 |none|

> 返回示例

> 200 Response

```json
{
  "id": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» id|integer|false|none||none|

<a id="opIdteacherDeleteChapter"></a>

## DELETE 删除章节

DELETE /v1/chapter/delete/{id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdchapterChapterList"></a>

## GET 章节列表

GET /v1/chapter/list

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|course_id|query|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "list": [
    {
      "course_id": 0,
      "id": 0,
      "materials": [
        {
          "ai_status": 0,
          "chapter_id": 0,
          "file_hash": "string",
          "file_size": 0,
          "id": 0,
          "sort": 0,
          "title": "string",
          "type": 0,
          "url": "string"
        }
      ],
      "sort": 0,
      "title": "string"
    }
  ]
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» list|[object]|false|none||none|
|»» course_id|integer|true|none||none|
|»» id|integer|true|none||none|
|»» materials|[object]|true|none||none|
|»»» ai_status|integer|true|none||none|
|»»» chapter_id|integer|true|none||none|
|»»» file_hash|string|true|none||none|
|»»» file_size|integer|true|none||none|
|»»» id|integer|true|none||none|
|»»» sort|integer|true|none||none|
|»»» title|string|true|none||none|
|»»» type|integer|true|none||none|
|»»» url|string|true|none||none|
|»» sort|integer|true|none||none|
|»» title|string|true|none||none|

<a id="opIdteacherUpdateChapter"></a>

## PUT 更新章节

PUT /v1/chapter/update/{id}

> Body 请求参数

```json
{
  "sort": 0,
  "title": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|
|body|body|object| 否 |none|
|» sort|body|integer| 否 |none|
|» title|body|string| 否 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdteacherCreateCourse"></a>

## POST 创建课程(教师)

POST /v1/course/create

> Body 请求参数

```json
{
  "cover": "string",
  "description": "string",
  "title": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» cover|body|string| 是 |none|
|» description|body|string| 是 |none|
|» title|body|string| 是 |none|

> 返回示例

> 200 Response

```json
{
  "id": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» id|integer|false|none||none|

<a id="opIdteacherDeleteCourse"></a>

## DELETE 删除课程(教师)

DELETE /v1/course/delete/{id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdcourseCourseDetail"></a>

## GET 课程详情

GET /v1/course/detail/{id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "chapters": [
    {
      "course_id": 0,
      "id": 0,
      "materials": [
        {
          "ai_status": 0,
          "chapter_id": 0,
          "file_hash": "string",
          "file_size": 0,
          "id": 0,
          "sort": 0,
          "title": "string",
          "type": 0,
          "url": "string"
        }
      ],
      "sort": 0,
      "title": "string"
    }
  ],
  "course": {
    "cover": "string",
    "create_time": 0,
    "description": "string",
    "id": 0,
    "status": 0,
    "teacher_id": 0,
    "title": "string"
  }
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» chapters|[object]|false|none||none|
|»» course_id|integer|true|none||none|
|»» id|integer|true|none||none|
|»» materials|[object]|true|none||none|
|»»» ai_status|integer|true|none||none|
|»»» chapter_id|integer|true|none||none|
|»»» file_hash|string|true|none||none|
|»»» file_size|integer|true|none||none|
|»»» id|integer|true|none||none|
|»»» sort|integer|true|none||none|
|»»» title|string|true|none||none|
|»»» type|integer|true|none||none|
|»»» url|string|true|none||none|
|»» sort|integer|true|none||none|
|»» title|string|true|none||none|
|» course|object|false|none||none|
|»» cover|string|true|none||none|
|»» create_time|integer|true|none||none|
|»» description|string|true|none||none|
|»» id|integer|true|none||none|
|»» status|integer|true|none||none|
|»» teacher_id|integer|true|none||none|
|»» title|string|true|none||none|

<a id="opIdcourseCourseList"></a>

## GET 课程列表

GET /v1/course/list

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|page|query|integer| 是 |none|
|size|query|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "list": [
    {
      "cover": "string",
      "create_time": 0,
      "description": "string",
      "id": 0,
      "status": 0,
      "teacher_id": 0,
      "title": "string"
    }
  ],
  "total": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» list|[object]|false|none||none|
|»» cover|string|true|none||none|
|»» create_time|integer|true|none||none|
|»» description|string|true|none||none|
|»» id|integer|true|none||none|
|»» status|integer|true|none||none|
|»» teacher_id|integer|true|none||none|
|»» title|string|true|none||none|
|» total|integer|false|none||none|

<a id="opIdteacherCourseStudents"></a>

## GET 查看课程已选学生列表(教师)

GET /v1/course/students

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|course_id|query|integer| 是 |none|
|page|query|integer| 是 |none|
|size|query|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "list": [
    {
      "avatar": "string",
      "email": "string",
      "enroll_time": 0,
      "nickname": "string",
      "user_id": 0
    }
  ],
  "total": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» list|[object]|false|none||none|
|»» avatar|string|true|none||none|
|»» email|string|true|none||none|
|»» enroll_time|integer|true|none||none|
|»» nickname|string|true|none||none|
|»» user_id|integer|true|none||none|
|» total|integer|false|none||none|

<a id="opIdteacherUpdateCourse"></a>

## PUT 更新课程(教师)

PUT /v1/course/update/{id}

> Body 请求参数

```json
{
  "cover": "string",
  "description": "string",
  "status": 0,
  "title": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|
|body|body|object| 否 |none|
|» cover|body|string| 否 |none|
|» description|body|string| 否 |none|
|» status|body|integer| 否 |none|
|» title|body|string| 否 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdenrollmentCheckEnrollment"></a>

## GET 检查是否已选课

GET /v1/enrollment/check

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|course_id|query|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "is_enrolled": true
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» is_enrolled|boolean|false|none||none|

<a id="opIdenrollmentDropCourse"></a>

## POST 学生退课

POST /v1/enrollment/drop

> Body 请求参数

```json
{
  "course_id": 0
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|[enrollmentDropCourseBody](#schemaenrollmentdropcoursebody)| 否 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdenrollmentEnrollCourse"></a>

## POST 学生选课

POST /v1/enrollment/enroll

> Body 请求参数

```json
{
  "course_id": 0
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|[enrollmentDropCourseBody](#schemaenrollmentdropcoursebody)| 否 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdenrollmentMyEnrollmentList"></a>

## GET 我的选课列表

GET /v1/enrollment/list

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|page|query|integer| 是 |none|
|size|query|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "list": [
    {
      "cover": "string",
      "description": "string",
      "enroll_time": 0,
      "id": 0,
      "status": 0,
      "teacher_id": 0,
      "title": "string"
    }
  ],
  "total": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» list|[object]|false|none||none|
|»» cover|string|true|none||none|
|»» description|string|true|none||none|
|»» enroll_time|integer|true|none||none|
|»» id|integer|true|none||none|
|»» status|integer|true|none||none|
|»» teacher_id|integer|true|none||none|
|»» title|string|true|none||none|
|» total|integer|false|none||none|

<a id="opIdteacherCreateMaterial"></a>

## POST 上传课件(绑定资源)

POST /v1/material/create

> Body 请求参数

```json
{
  "chapter_id": 0,
  "file_hash": "string",
  "file_size": 0,
  "sort": 0,
  "title": "string",
  "type": "2",
  "url": "string"
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» chapter_id|body|integer| 是 |none|
|» file_hash|body|string| 是 |none|
|» file_size|body|integer| 是 |none|
|» sort|body|integer| 否 |none|
|» title|body|string| 是 |none|
|» type|body|integer| 是 |2:PDF 3:文档|
|» url|body|string| 是 |none|

#### 枚举值

|属性|值|
|---|---|
|» type|2|
|» type|3|

> 返回示例

> 200 Response

```json
{
  "id": 0
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» id|integer|false|none||none|

<a id="opIdteacherDeleteMaterial"></a>

## DELETE 删除课件

DELETE /v1/material/delete/{id}

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|id|path|integer| 是 |none|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

<a id="opIdmaterialMaterialList"></a>

## GET 课件列表

GET /v1/material/list

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|chapter_id|query|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "list": [
    {
      "ai_status": 0,
      "chapter_id": 0,
      "file_hash": "string",
      "file_size": 0,
      "id": 0,
      "sort": 0,
      "title": "string",
      "type": 0,
      "url": "string"
    }
  ]
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» list|[object]|false|none||none|
|»» ai_status|integer|true|none||none|
|»» chapter_id|integer|true|none||none|
|»» file_hash|string|true|none||none|
|»» file_size|integer|true|none||none|
|»» id|integer|true|none||none|
|»» sort|integer|true|none||none|
|»» title|string|true|none||none|
|»» type|integer|true|none||none|
|»» url|string|true|none||none|

<a id="opIdprogressGetStudyProgress"></a>

## GET 获取学习进度

GET /v1/progress/get

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|course_id|query|integer| 是 |none|

> 返回示例

> 200 Response

```json
{
  "list": [
    {
      "chapter_id": 0,
      "material_id": 0,
      "progress": 0
    }
  ]
}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

状态码 **200**

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|» list|[object]|false|none||none|
|»» chapter_id|integer|true|none||none|
|»» material_id|integer|true|none||none|
|»» progress|integer|true|none||none|

<a id="opIdprogressUpdateStudyProgress"></a>

## POST 更新学习进度

POST /v1/progress/update

> Body 请求参数

```json
{
  "chapter_id": 0,
  "course_id": 0,
  "material_id": 0,
  "progress": 0
}
```

### 请求参数

|名称|位置|类型|必选|说明|
|---|---|---|---|---|
|body|body|object| 否 |none|
|» chapter_id|body|integer| 是 |none|
|» course_id|body|integer| 是 |none|
|» material_id|body|integer| 是 |none|
|» progress|body|integer| 是 |0~100|

> 返回示例

> 200 Response

```json
{}
```

### 返回结果

|状态码|状态码含义|说明|数据模型|
|---|---|---|---|
|200|[OK](https://tools.ietf.org/html/rfc7231#section-6.3.1)|none|Inline|

### 返回数据结构

# 数据模型

<h2 id="tocS_enrollmentDropCourseBody">enrollmentDropCourseBody</h2>

<a id="schemaenrollmentdropcoursebody"></a>
<a id="schema_enrollmentDropCourseBody"></a>
<a id="tocSenrollmentdropcoursebody"></a>
<a id="tocsenrollmentdropcoursebody"></a>

```json
{
  "course_id": 0
}

```

### 属性

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|course_id|integer|true|none||none|

<h2 id="tocS_aiAskQuestionBody">aiAskQuestionBody</h2>

<a id="schemaaiaskquestionbody"></a>
<a id="schema_aiAskQuestionBody"></a>
<a id="tocSaiaskquestionbody"></a>
<a id="tocsaiaskquestionbody"></a>

```json
{
  "course_id": 0,
  "question": "string",
  "session_id": "string"
}

```

### 属性

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|course_id|integer|true|none||none|
|question|string|true|none||none|
|session_id|string|false|none||多轮对话标识；首轮不传|

<h2 id="tocS_teacherGenerateCoursewareBody">teacherGenerateCoursewareBody</h2>

<a id="schemateachergeneratecoursewarebody"></a>
<a id="schema_teacherGenerateCoursewareBody"></a>
<a id="tocSteachergeneratecoursewarebody"></a>
<a id="tocsteachergeneratecoursewarebody"></a>

```json
{
  "chapter_id": 0,
  "requirements": "string",
  "session_id": "string"
}

```

### 属性

|名称|类型|必选|约束|中文名|说明|
|---|---|---|---|---|---|
|chapter_id|integer|true|none||none|
|requirements|string|true|none||none|
|session_id|string|false|none||多轮对话标识；首轮不传|

