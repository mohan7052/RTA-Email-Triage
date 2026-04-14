"""
Test suite for RTA Email Triage System
"""

import json
import sys
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.modules.preprocessing import preprocessor
from src.modules.rag import compliance_rag
from src.modules.orchestrator import triage_orchestrator
from src.logger import get_logger
from tests.sample_data import (
    get_compliance_documents, get_sample_emails, get_test_cases
)

logger = get_logger("test_suite")


class TriageSystemTests:
    """Test suite for triage system"""
    
    def __init__(self):
        """Initialize test suite"""
        self.results = []
        self.logger = logger
    
    def setup(self):
        """Setup test environment"""
        try:
            self.logger.info("=" * 60)
            self.logger.info("SETUP: Ingesting compliance documents")
            self.logger.info("=" * 60)
            
            docs = get_compliance_documents()
            compliance_rag.ingest_documents(docs)
            
            self.logger.info(f"✓ Loaded {len(docs)} compliance documents")
            self.logger.info(f"✓ Vector DB size: {compliance_rag.vector_db.index.ntotal}")
            print()
            
        except Exception as e:
            self.logger.error(f"Setup failed: {str(e)}")
            raise
    
    def test_preprocessing(self):
        """Test email preprocessing"""
        self.logger.info("=" * 60)
        self.logger.info("TEST 1: Email Preprocessing")
        self.logger.info("=" * 60)
        
        emails = get_sample_emails()
        
        for email in emails[:2]:  # Test first 2
            try:
                processed = preprocessor.preprocess(email)
                self.logger.info(f"✓ Preprocessed {email.email_id}")
                self.logger.info(f"  Subject: {processed.subject}")
                self.logger.info(f"  Body length: {len(processed.body)} chars")
                
            except Exception as e:
                self.logger.error(f"✗ Preprocessing failed: {str(e)}")
        
        print()
    
    def test_classification(self):
        """Test email classification"""
        self.logger.info("=" * 60)
        self.logger.info("TEST 2: Email Classification")
        self.logger.info("=" * 60)
        
        test_cases = get_test_cases()
        
        for test_case in test_cases[:3]:  # Test first 3
            email = test_case["email"]
            expected = test_case["expected_classification"]
            
            try:
                result = triage_orchestrator._classify_email(
                    triage_orchestrator.preprocessor.preprocess(email)
                )
                
                match = "✓" if result.query_type.value == expected else "✗"
                self.logger.info(
                    f"{match} {email.email_id}: {result.query_type.value} "
                    f"(confidence: {result.confidence_score:.2f}, expected: {expected})"
                )
                
            except Exception as e:
                self.logger.error(f"✗ Classification failed: {str(e)}")
        
        print()
    
    def test_complete_pipeline(self):
        """Test complete triage pipeline"""
        self.logger.info("=" * 60)
        self.logger.info("TEST 3: Complete Triage Pipeline")
        self.logger.info("=" * 60)
        
        test_cases = get_test_cases()
        
        for i, test_case in enumerate(test_cases[:2], 1):  # Test first 2
            email = test_case["email"]
            expected_team = test_case["expected_team"]
            
            try:
                self.logger.info(f"\n[Email {i}] {test_case['name']}")
                result = triage_orchestrator.process_email(email)
                
                # Verify results
                team_match = "✓" if result.assigned_team == expected_team else "✗"
                
                self.logger.info(f"  Classification: {result.classification.value} "
                                f"(confidence: {result.classification_confidence:.2f})")
                self.logger.info(f"  {team_match} Team: {result.assigned_team} (expected: {expected_team})")
                self.logger.info(f"  Action: {result.action.value}")
                self.logger.info(f"  Urgency: {result.extracted_fields.urgency.value}")
                self.logger.info(f"  Compliance: {'PASSED' if result.compliance_check_passed else 'FAILED'}")
                self.logger.info(f"  Risk Level: {result.risk_level}")
                self.logger.info(f"  Processing Time: {result.processing_time_seconds:.2f}s")
                self.logger.info(f"  Summary: {result.bullet_points[:1]}")
                
                self.results.append({
                    "test_name": test_case["name"],
                    "email_id": result.email_id,
                    "classification": result.classification.value,
                    "team": result.assigned_team,
                    "action": result.action.value,
                    "passed": result.assigned_team == expected_team
                })
                
            except Exception as e:
                self.logger.error(f"✗ Pipeline failed for {email.email_id}: {str(e)}")
                import traceback
                traceback.print_exc()
        
        print()
    
    def test_rag_retrieval(self):
        """Test RAG compliance document retrieval"""
        self.logger.info("=" * 60)
        self.logger.info("TEST 4: RAG Compliance Retrieval")
        self.logger.info("=" * 60)
        
        test_queries = [
            "Bank account update procedure",
            "Legal heir claim requirements",
            "Transaction rejection reasons"
        ]
        
        for query in test_queries:
            try:
                docs = compliance_rag.retrieve_context(query, k=2)
                self.logger.info(f"Query: '{query}'")
                self.logger.info(f"✓ Retrieved {len(docs)} documents")
                if docs:
                    self.logger.info(f"  Preview: {docs[0][:100]}...")
                
            except Exception as e:
                self.logger.error(f"✗ RAG retrieval failed: {str(e)}")
        
        print()
    
    def generate_report(self):
        """Generate test report"""
        self.logger.info("=" * 60)
        self.logger.info("TEST SUMMARY")
        self.logger.info("=" * 60)
        
        if self.results:
            passed = sum(1 for r in self.results if r["passed"])
            total = len(self.results)
            
            self.logger.info(f"Tests Passed: {passed}/{total}")
            self.logger.info(f"Success Rate: {(passed/total)*100:.1f}%")
            self.logger.info("\nDetailed Results:")
            
            for result in self.results:
                status = "✓ PASS" if result["passed"] else "✗ FAIL"
                self.logger.info(f"{status}: {result['test_name']}")
                self.logger.info(f"       {result['classification']} -> {result['team']} ({result['action']})")
        
        print()
    
    def run_all_tests(self):
        """Run all tests"""
        try:
            self.setup()
            self.test_preprocessing()
            self.test_classification()
            self.test_rag_retrieval()
            self.test_complete_pipeline()
            self.generate_report()
            
            self.logger.info("=" * 60)
            self.logger.info("ALL TESTS COMPLETED SUCCESSFULLY")
            self.logger.info("=" * 60)
            
        except Exception as e:
            self.logger.error(f"Test suite failed: {str(e)}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    tests = TriageSystemTests()
    tests.run_all_tests()
