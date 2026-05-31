from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum


class OrganizeMode(str, Enum):
    DATE = 'date'
    TYPE = 'type'
    CONTENT = 'content'


class ExecutionStrategy(str, Enum):
    HARDLINK = 'hardlink'
    SYMLINK = 'symlink'
    COPY = 'copy'


class OperationStatus(str, Enum):
    PENDING = 'pending'
    SUCCESS = 'success'
    FAILED = 'failed'
    SKIPPED = 'skipped'
    ROLLED_BACK = 'rolled_back'


@dataclass
class Operation:
    source_path: str
    destination_path: str
    mode_source: OrganizeMode
    classification_reason: str
    execution_strategy: ExecutionStrategy = ExecutionStrategy.HARDLINK
    status: OperationStatus = OperationStatus.PENDING
    failure_reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'source_path': self.source_path,
            'destination_path': self.destination_path,
            'mode_source': self.mode_source.value,
            'classification_reason': self.classification_reason,
            'execution_strategy': self.execution_strategy.value,
            'status': self.status.value,
            'failure_reason': self.failure_reason,
            'metadata': self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Operation':
        if 'source' in data and 'destination' in data:
            return cls._from_legacy_dict(data)
        return cls(
            source_path=data['source_path'],
            destination_path=data['destination_path'],
            mode_source=OrganizeMode(data.get('mode_source', 'content')),
            classification_reason=data.get('classification_reason', ''),
            execution_strategy=ExecutionStrategy(data.get('execution_strategy', 'hardlink')),
            status=OperationStatus(data.get('status', 'pending')),
            failure_reason=data.get('failure_reason'),
            metadata=data.get('metadata', {}),
        )

    @classmethod
    def _from_legacy_dict(cls, data: Dict[str, Any]) -> 'Operation':
        execution_strategy = ExecutionStrategy(data.get('link_type', 'hardlink'))
        status = OperationStatus(data.get('status', 'pending'))
        return cls(
            source_path=data['source'],
            destination_path=data['destination'],
            mode_source=OrganizeMode.CONTENT,
            classification_reason=data.get('classification_reason', 'Legacy operation'),
            execution_strategy=execution_strategy,
            status=status,
            failure_reason=data.get('failure_reason'),
            metadata={
                'legacy': True,
                'original_source': data.get('source'),
                'original_destination': data.get('destination'),
                'original_link_type': data.get('link_type'),
            },
        )


def legacy_operation_list_to_unified(legacy_ops: List[Dict[str, Any]]) -> List[Operation]:
    return [Operation.from_dict(op) for op in legacy_ops]
