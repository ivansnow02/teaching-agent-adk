---
trigger: model_decision
description: when creating new files
---

.
├── README.md
├── agent.proto
├── config.toml
├── pyproject.toml
├── src
│   ├── __init__.py
│   ├── __pycache__
│   │   ├── agent_pb2.cpython-313.pyc
│   │   ├── agent_pb2_grpc.cpython-313.pyc
│   │   └── grpc_server.cpython-313.pyc
│   ├── agent_pb2.py
│   ├── agent_pb2_grpc.py
│   ├── agents
│   │   ├── __init__.py
│   │   ├── __pycache__
│   │   │   └── __init__.cpython-313.pyc
│   │   ├── content_generator
│   │   │   ├── __pycache__
│   │   │   │   ├── definition.cpython-313.pyc
│   │   │   │   └── schema.cpython-313.pyc
│   │   │   ├── definition.py
│   │   │   ├── prompts.toml
│   │   │   └── schema.py
│   │   ├── course_outline_agent
│   │   │   ├── __pycache__
│   │   │   │   └── definition.cpython-313.pyc
│   │   │   ├── definition.py
│   │   │   └── prompts.toml
│   │   ├── grader_agent
│   │   │   ├── __pycache__
│   │   │   │   └── definition.cpython-313.pyc
│   │   │   ├── definition.py
│   │   │   └── prompts.toml
│   │   ├── qa_agent
│   │   │   ├── __pycache__
│   │   │   │   └── definition.cpython-313.pyc
│   │   │   ├── definition.py
│   │   │   └── prompts.toml
│   │   ├── rag_agent
│   │   │   ├── __pycache__
│   │   │   │   ├── definition.cpython-313.pyc
│   │   │   │   └── schema.cpython-313.pyc
│   │   │   ├── definition.py
│   │   │   ├── prompts.toml
│   │   │   └── schema.py
│   │   ├── router
│   │   │   ├── __pycache__
│   │   │   │   └── definition.cpython-313.pyc
│   │   │   ├── definition.py
│   │   │   └── prompts.toml
│   │   └── time_agent
│   │       ├── __pycache__
│   │       │   └── definition.cpython-313.pyc
│   │       ├── definition.py
│   │       └── prompts.toml
│   ├── core
│   │   ├── __init__.py
│   │   ├── __pycache__
│   │   │   ├── __init__.cpython-313.pyc
│   │   │   ├── exceptions.cpython-313.pyc
│   │   │   ├── llm_adapter.cpython-313.pyc
│   │   │   └── prompts.cpython-313.pyc
│   │   ├── exceptions.py
│   │   ├── llm_adapter.py
│   │   └── prompts.py
│   ├── grpc_server.py
│   ├── main.py
│   ├── rag_engine
│   │   ├── __init__.py
│   │   ├── __pycache__
│   │   │   ├── __init__.cpython-313.pyc
│   │   │   ├── data_preparation.cpython-313.pyc
│   │   │   ├── index_construction.cpython-313.pyc
│   │   │   ├── main.cpython-313.pyc
│   │   │   └── retrieval_optimization.cpython-313.pyc
│   │   ├── data_preparation.py
│   │   ├── index_construction.py
│   │   ├── main.py
│   │   └── retrieval_optimization.py
│   ├── teaching_agent_adk.egg-info
│   │   ├── PKG-INFO
│   │   ├── SOURCES.txt
│   │   ├── dependency_links.txt
│   │   ├── requires.txt
│   │   └── top_level.txt
│   └── tools
│       ├── __init__.py
│       ├── __pycache__
│       │   ├── __init__.cpython-313.pyc
│       │   ├── base.cpython-313.pyc
│       │   └── rag.cpython-313.pyc
│       ├── base.py
│       └── rag.py
└── uv.lock
