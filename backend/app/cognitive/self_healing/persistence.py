"""Persistence repository for Self-Healing defect records, recovery actions, and playbooks."""

import aiosqlite
import json
from pathlib import Path
from typing import List, Optional
from datetime import datetime

from backend.app.cognitive.self_healing.models import (
    CodePatch,
    FailureCategory,
    FailureSeverity,
    RecoveryActionRecord,
    RecoveryPlaybook,
    RecoveryStrategyType,
    RepairRecord,
    RepairRiskTier,
    RepairStatus,
    SubsystemType,
)
from backend.app.core.logging import logger


class SelfHealingRepository:
    """Stores defect reports, code patches, recovery actions, and verified playbooks in SQLite."""

    def __init__(self, db_path: Optional[Path] = None):
        root = Path(__file__).resolve().parent.parent.parent.parent.parent
        self.db_path = db_path or (root / "project_data" / "self_healing.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialized = False

    async def initialize(self):
        """Create tables and enable WAL mode."""
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("PRAGMA journal_mode=WAL;")
            await db.execute("PRAGMA synchronous=NORMAL;")
            await db.execute("PRAGMA cache_size=-64000;")
            await db.execute("PRAGMA temp_store=MEMORY;")
            await db.execute("PRAGMA mmap_size=268435456;")
            await db.execute("PRAGMA busy_timeout=10000;")

            # 1. Repair records table (code patching)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS repair_records (
                    repair_id TEXT PRIMARY KEY,
                    defect_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    risk_tier TEXT NOT NULL,
                    defect_summary TEXT NOT NULL,
                    affected_files TEXT NOT NULL,
                    patches TEXT NOT NULL,
                    test_results TEXT NOT NULL,
                    rollback_available INTEGER NOT NULL,
                    backup_paths TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    resolved_at TEXT,
                    error_message TEXT
                );
            """)
            await db.execute("CREATE INDEX IF NOT EXISTS idx_repair_records_created ON repair_records (created_at DESC);")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_repair_records_status ON repair_records (status);")

            # 2. Recovery actions table (Phase B operational recoveries)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS recovery_actions (
                    recovery_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    subsystem TEXT NOT NULL,
                    failure_category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    status TEXT NOT NULL,
                    risk_tier TEXT NOT NULL,
                    approval_id TEXT,
                    task_id TEXT,
                    verified INTEGER NOT NULL,
                    verification_details TEXT NOT NULL,
                    error_message TEXT,
                    duration_ms REAL NOT NULL,
                    timestamp REAL NOT NULL
                );
            """)
            await db.execute("CREATE INDEX IF NOT EXISTS idx_recovery_actions_ts ON recovery_actions (timestamp DESC);")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_recovery_actions_sub ON recovery_actions (subsystem);")

            # 3. Recovery playbooks table (Phase B verified resolution memory)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS recovery_playbooks (
                    fingerprint TEXT PRIMARY KEY,
                    subsystem TEXT NOT NULL,
                    failure_category TEXT NOT NULL,
                    verified_strategy TEXT NOT NULL,
                    success_count INTEGER NOT NULL,
                    failure_count INTEGER NOT NULL,
                    avg_recovery_ms REAL NOT NULL,
                    last_verified_at REAL NOT NULL
                );
            """)
            await db.execute("CREATE INDEX IF NOT EXISTS idx_recovery_playbooks_sub ON recovery_playbooks (subsystem);")
            await db.commit()

        self._initialized = True
        logger.info(f"Initialized Self-Healing DB at {self.db_path}")

    # =========================================================================
    # Repair Records (Code Patches)
    # =========================================================================
    async def save_record(self, record: RepairRecord):
        await self.initialize()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR REPLACE INTO repair_records (
                    repair_id, defect_id, status, risk_tier, defect_summary,
                    affected_files, patches, test_results, rollback_available,
                    backup_paths, created_at, resolved_at, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                record.repair_id,
                record.defect_id,
                record.status.value,
                record.risk_tier.value,
                record.defect_summary,
                json.dumps(record.affected_files),
                json.dumps([p.model_dump() for p in record.patches]),
                json.dumps(record.test_results),
                1 if record.rollback_available else 0,
                json.dumps(record.backup_paths),
                record.created_at.isoformat(),
                record.resolved_at.isoformat() if record.resolved_at else None,
                record.error_message
            ))
            await db.commit()

    async def get_record(self, repair_id: str) -> Optional[RepairRecord]:
        await self.initialize()
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT * FROM repair_records WHERE repair_id = ?", (repair_id,)) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                return self._row_to_record(row)

    async def list_records(self, limit: int = 50) -> List[RepairRecord]:
        await self.initialize()
        records = []
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT * FROM repair_records ORDER BY created_at DESC LIMIT ?", (limit,)) as cursor:
                async for row in cursor:
                    records.append(self._row_to_record(row))
        return records

    def _row_to_record(self, row) -> RepairRecord:
        patches_data = json.loads(row[6])
        patches = [CodePatch(**p) for p in patches_data]
        return RepairRecord(
            repair_id=row[0],
            defect_id=row[1],
            status=RepairStatus(row[2]),
            risk_tier=RepairRiskTier(row[3]),
            defect_summary=row[4],
            affected_files=json.loads(row[5]),
            patches=patches,
            test_results=json.loads(row[7]),
            rollback_available=bool(row[8]),
            backup_paths=json.loads(row[9]),
            created_at=datetime.fromisoformat(row[10]),
            resolved_at=datetime.fromisoformat(row[11]) if row[11] else None,
            error_message=row[12]
        )

    # =========================================================================
    # Recovery Actions (Phase B Runtime Recovery)
    # =========================================================================
    async def save_recovery_action(self, action: RecoveryActionRecord):
        await self.initialize()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR REPLACE INTO recovery_actions (
                    recovery_id, incident_id, subsystem, failure_category,
                    severity, strategy, status, risk_tier, approval_id,
                    task_id, verified, verification_details, error_message,
                    duration_ms, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                action.recovery_id,
                action.incident_id,
                action.subsystem.value,
                action.failure_category.value,
                action.severity.value,
                action.strategy.value,
                action.status.value,
                action.risk_tier.value,
                action.approval_id,
                action.task_id,
                1 if action.verified else 0,
                json.dumps(action.verification_details),
                action.error_message,
                action.duration_ms,
                action.timestamp
            ))
            await db.commit()

    async def get_recovery_action(self, recovery_id: str) -> Optional[RecoveryActionRecord]:
        await self.initialize()
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT * FROM recovery_actions WHERE recovery_id = ?", (recovery_id,)) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                return self._row_to_recovery_action(row)

    async def list_recovery_actions(self, limit: int = 50) -> List[RecoveryActionRecord]:
        await self.initialize()
        actions = []
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT * FROM recovery_actions ORDER BY timestamp DESC LIMIT ?", (limit,)) as cursor:
                async for row in cursor:
                    actions.append(self._row_to_recovery_action(row))
        return actions

    def _row_to_recovery_action(self, row) -> RecoveryActionRecord:
        return RecoveryActionRecord(
            recovery_id=row[0],
            incident_id=row[1],
            subsystem=SubsystemType(row[2]),
            failure_category=FailureCategory(row[3]),
            severity=FailureSeverity(row[4]),
            strategy=RecoveryStrategyType(row[5]),
            status=RepairStatus(row[6]),
            risk_tier=RepairRiskTier(row[7]),
            approval_id=row[8],
            task_id=row[9],
            verified=bool(row[10]),
            verification_details=json.loads(row[11]),
            error_message=row[12],
            duration_ms=row[13],
            timestamp=row[14]
        )

    # =========================================================================
    # Recovery Playbooks (Verified Procedures Memory)
    # =========================================================================
    async def save_playbook(self, playbook: RecoveryPlaybook):
        await self.initialize()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR REPLACE INTO recovery_playbooks (
                    fingerprint, subsystem, failure_category, verified_strategy,
                    success_count, failure_count, avg_recovery_ms, last_verified_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                playbook.fingerprint,
                playbook.subsystem.value,
                playbook.failure_category.value,
                playbook.verified_strategy.value,
                playbook.success_count,
                playbook.failure_count,
                playbook.avg_recovery_ms,
                playbook.last_verified_at
            ))
            await db.commit()

    async def get_playbook(self, fingerprint: str) -> Optional[RecoveryPlaybook]:
        await self.initialize()
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT * FROM recovery_playbooks WHERE fingerprint = ?", (fingerprint,)) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                return RecoveryPlaybook(
                    fingerprint=row[0],
                    subsystem=SubsystemType(row[1]),
                    failure_category=FailureCategory(row[2]),
                    verified_strategy=RecoveryStrategyType(row[3]),
                    success_count=row[4],
                    failure_count=row[5],
                    avg_recovery_ms=row[6],
                    last_verified_at=row[7]
                )

    async def list_playbooks(self) -> List[RecoveryPlaybook]:
        await self.initialize()
        playbooks = []
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT * FROM recovery_playbooks ORDER BY success_count DESC") as cursor:
                async for row in cursor:
                    playbooks.append(RecoveryPlaybook(
                        fingerprint=row[0],
                        subsystem=SubsystemType(row[1]),
                        failure_category=FailureCategory(row[2]),
                        verified_strategy=RecoveryStrategyType(row[3]),
                        success_count=row[4],
                        failure_count=row[5],
                        avg_recovery_ms=row[6],
                        last_verified_at=row[7]
                    ))
        return playbooks


self_healing_repo = SelfHealingRepository()
