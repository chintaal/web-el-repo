"""Document Intelligence — turns raw documents into stable structured knowledge.

Public surface lives in :mod:`di.api` and :mod:`di.schemas`. Everything under
:mod:`di.parsers`, :mod:`di.fusion`, :mod:`di.semantics`, etc. is internal and
must not be imported by external services — those layers can change shape at
any time. The wire contract is the Pydantic schemas only.
"""

__version__ = "0.1.0"
