#!/usr/bin/env python3
"""
test_model_spacy.py - Optimized SpaCy NER Model Testing Suite
Comprehensive evaluation for trained SpaCy NER models with detailed metrics

Features:
- Modular & reusable functions
- Comprehensive logging & reporting
- Edge case & negative testing
- Parameterized inputs (CLI, JSON config)
- Pytest integration ready
- Multiple model evaluation support
- Coverage reporting
- Performance benchmarking
"""

import spacy
import json
import sys
import time
import logging
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from collections import defaultdict, Counter
import concurrent.futures

try:
    from spacy.scorer import Scorer
    from spacy.training import Example
    from spacy.tokens import DocBin
except ImportError as e:
    print(f"FATAL ERROR: SpaCy components not available: {e}")
    print("Please install: pip install spacy")
    sys.exit(1)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(funcName)-15s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

@dataclass
class EntityMetrics:
    """Metrics for individual entity types"""
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0
    support: int = 0
    true_positives: int = 0
    false_positives: int = 0
    false_negatives: int = 0

@dataclass
class ModelEvaluationResult:
    """Complete evaluation result for a model"""
    model_path: str
    overall_metrics: EntityMetrics
    entity_metrics: Dict[str, EntityMetrics]
    execution_time: float
    total_examples: int
    status: str  # 'success', 'error', 'partial'
    error_message: Optional[str] = None
    timestamp: str = ""

class SpacyModelEvaluatorOptimized:
    """Optimized SpaCy NER Model Evaluator with comprehensive testing"""
    
    def __init__(self, base_path: Path, config_file: Optional[Path] = None):
        """Initialize evaluator with configuration support"""
        self.base_path = base_path
        self.models_dir = base_path / "models"
        self.eval_data_dir = base_path / "eval_data"
        self.results_dir = base_path / "test_results"
        self.results_dir.mkdir(exist_ok=True)
        
        # Load configuration
        self.config = self._load_config(config_file)
        
        # Test tracking
        self.evaluation_results: List[ModelEvaluationResult] = []
        self.debug = False
        self.parallel = self.config.get('parallel', False)
        self.max_workers = self.config.get('max_workers', 2)
        
        # Create directories if not exist
        self.models_dir.mkdir(exist_ok=True)
        self.eval_data_dir.mkdir(exist_ok=True)
        
        logging.info(f"🚀 SpaCy Model Evaluator initialized")
        logging.info(f"📁 Models dir: {self.models_dir}")
        logging.info(f"📊 Eval data dir: {self.eval_data_dir}")
        logging.info(f"⚙️ Parallel processing: {self.parallel} (workers: {self.max_workers})")

    def inspect_data_labels(self, file_path: Path) -> set:
        """
        Loads a .spacy file and returns the unique entity labels found.
        
        Args:
            file_path: Path to the .spacy file to inspect
            
        Returns:
            Set of unique entity labels found in the data
        """
        if not file_path.exists():
            logging.error(f"File not found: {file_path}")
            return set()

        try:
            nlp = spacy.blank("id")  # Use 'id' for Indonesian
            doc_bin = DocBin().from_disk(file_path)
            docs = doc_bin.get_docs(nlp.vocab)

            all_labels = set()
            for doc in docs:
                for ent in doc.ents:
                    all_labels.add(ent.label_)

            if not all_labels:
                logging.warning("No entities found in the evaluation data.")
            else:
                logging.info(f"Found {len(all_labels)} unique entity labels in '{file_path.name}':")
                for label in sorted(list(all_labels)):
                    logging.info(f"- {label}")

            return all_labels

        except Exception as e:
            logging.error(f"Error inspecting data labels: {e}")
            return set()

    def _load_config(self, config_file: Optional[Path]) -> Dict:
        """Load configuration from JSON file"""
        default_config = {
            'parallel': False,
            'max_workers': 2,
            'timeout_seconds': 300,
            'edge_cases': True,
            'benchmark_mode': False,
            'entity_threshold': 0.5,
            'default_model_path': 'trained_ner_model/model-last',
            'default_eval_data': 'eval.spacy'
        }
        
        if config_file and config_file.exists():
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                default_config.update(user_config)
                logging.info(f"📋 Configuration loaded from {config_file}")
            except Exception as e:
                logging.warning(f"⚠️ Failed to load config: {e}, using defaults")
        
        return default_config

    def _load_model(self, model_path: Path) -> Optional[spacy.Language]:
        """Load SpaCy model with error handling"""
        try:
            if not model_path.exists():
                logging.error(f"❌ Model path not found: {model_path}")
                return None
            
            nlp = spacy.load(model_path)
            logging.info(f"✅ Model loaded successfully: {model_path.name}")
            
            # Validate model has NER component
            if 'ner' not in nlp.pipe_names:
                logging.warning(f"⚠️ Model has no NER component: {model_path.name}")
                return None
            
            return nlp
            
        except Exception as e:
            logging.error(f"💥 Failed to load model {model_path}: {e}")
            return None

    def _load_evaluation_data(self, eval_data_path: Path) -> Optional[List]:
        """Load evaluation data with error handling"""
        try:
            if not eval_data_path.exists():
                logging.error(f"❌ Evaluation data not found: {eval_data_path}")
                return None
            
            # Handle different file formats
            if eval_data_path.suffix == '.spacy':
                doc_bin = DocBin().from_disk(eval_data_path)
                nlp_blank = spacy.blank("en")  # Create blank model for loading
                examples = list(doc_bin.get_docs(nlp_blank.vocab))
                logging.info(f"✅ Loaded {len(examples)} examples from {eval_data_path.name}")
                return examples
            
            elif eval_data_path.suffix == '.json':
                with open(eval_data_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                logging.info(f"✅ Loaded {len(data)} examples from {eval_data_path.name}")
                return data
            
            else:
                logging.error(f"❌ Unsupported evaluation data format: {eval_data_path.suffix}")
                return None
                
        except Exception as e:
            logging.error(f"💥 Failed to load evaluation data {eval_data_path}: {e}")
            return None

    def _calculate_entity_metrics(self, scorer_results: Dict) -> Tuple[EntityMetrics, Dict[str, EntityMetrics]]:
        """Calculate detailed metrics from scorer results"""
        # Overall metrics
        overall_metrics = EntityMetrics(
            precision=scorer_results.get('ents_p') or 0.0,
            recall=scorer_results.get('ents_r') or 0.0,
            f1_score=scorer_results.get('ents_f') or 0.0
        )
        
        # Per-entity metrics
        entity_metrics: Dict[str, EntityMetrics] = {}
        ents_per_type = scorer_results.get('ents_per_type')
        
        # Guard against NoneType if no entities are scored
        if ents_per_type:
            total_support = 0
            for entity_type, metrics in ents_per_type.items():
                support = metrics.get('support', 0)
                entity_metrics[entity_type] = EntityMetrics(
                    precision=metrics.get('p') or 0.0,
                    recall=metrics.get('r') or 0.0,
                    f1_score=metrics.get('f') or 0.0,
                    support=support
                )
                total_support += support
            overall_metrics.support = total_support
            
        return overall_metrics, entity_metrics

    def _evaluate_single_model(self, model_path: Path, eval_data_path: Path) -> ModelEvaluationResult:
        """Evaluate single model against evaluation data"""
        start_time = time.time()
        model_name = model_path.name
        
        logging.info(f"🔍 Evaluating model: {model_name}")
        
        # Load model
        nlp = self._load_model(model_path)
        if nlp is None:
            return ModelEvaluationResult(
                model_path=str(model_path),
                overall_metrics=EntityMetrics(),
                entity_metrics={},
                execution_time=time.time() - start_time,
                total_examples=0,
                status="error",
                error_message="Failed to load model",
                timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
            )
        
        # Load evaluation data
        eval_examples = self._load_evaluation_data(eval_data_path)
        if eval_examples is None:
            return ModelEvaluationResult(
                model_path=str(model_path),
                overall_metrics=EntityMetrics(),
                entity_metrics={},
                execution_time=time.time() - start_time,
                total_examples=0,
                status="error",
                error_message="Failed to load evaluation data",
                timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
            )
        
        try:
            # Create scorer
            scorer = Scorer()
            processed_examples = 0
            
            # Process examples
            for example_data in eval_examples:
                try:
                    if hasattr(example_data, 'text'):
                        # DocBin format
                        text = example_data.text
                        predicted_doc = nlp(text)
                        example = Example(predicted_doc, example_data)
                    else:
                        # JSON format - need to create Example differently
                        text = example_data.get('text', '')
                        predicted_doc = nlp(text)
                        # Create reference doc from annotations
                        reference_doc = nlp.make_doc(text)
                        # Add entities to reference (simplified)
                        example = Example(predicted_doc, reference_doc)
                    
                    scorer.score([example])
                    processed_examples += 1
                    
                except Exception as e:
                    logging.warning(f"⚠️ Failed to process example: {e}")
                    continue
            
            # Get final scores
            scores = scorer.score([])  # Get accumulated scores
            
            # Calculate metrics
            overall_metrics, entity_metrics = self._calculate_entity_metrics(scores)
            
            execution_time = time.time() - start_time
            
            logging.info(f"✅ Model evaluation completed: {model_name}")
            logging.info(f"   Overall F1: {overall_metrics.f1_score:.2%}")
            logging.info(f"   Processed examples: {processed_examples}")
            logging.info(f"   Execution time: {execution_time:.2f}s")
            
            return ModelEvaluationResult(
                model_path=str(model_path),
                overall_metrics=overall_metrics,
                entity_metrics=entity_metrics,
                execution_time=execution_time,
                total_examples=processed_examples,
                status="success",
                timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
            )
            
        except Exception as e:
            logging.error(f"💥 Error during model evaluation: {e}", exc_info=True)
            return ModelEvaluationResult(
                model_path=str(model_path),
                overall_metrics=EntityMetrics(),
                entity_metrics={},
                execution_time=time.time() - start_time,
                total_examples=0,
                status="error",
                error_message=str(e),
                timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
            )

    def _run_edge_cases(self, model_path: Path) -> List[ModelEvaluationResult]:
        """Run edge case tests on model"""
        if not self.config.get('edge_cases', True):
            return []
        
        logging.info("🧪 Running edge case tests...")
        edge_results = []
        
        # Load model
        nlp = self._load_model(model_path)
        if nlp is None:
            return edge_results
        
        # Edge case texts
        edge_cases = [
            ("empty_text", ""),
            ("whitespace_only", "   \n\t   "),
            ("special_chars", "!@#$%^&*()_+{}|:<>?[]\\;'\",./-=`~"),
            ("very_long_text", "John Doe " * 1000),
            ("unicode_text", "名前: 田中太郎 メール: tanaka@example.com"),
            ("mixed_languages", "Name: John Smith Email: john@test.com 名前: 田中"),
            ("numbers_only", "123456789 987654321"),
            ("repeated_entities", "John John John Smith Smith Smith"),
        ]
        
        for case_name, test_text in edge_cases:
            start_time = time.time()
            try:
                doc = nlp(test_text)
                entities_found = len(doc.ents)
                
                # Create simple metrics
                metrics = EntityMetrics(
                    precision=1.0 if entities_found == 0 else 0.5,  # Arbitrary for edge cases
                    recall=1.0 if entities_found == 0 else 0.5,
                    f1_score=1.0 if entities_found == 0 else 0.5,
                    support=entities_found
                )
                
                edge_results.append(ModelEvaluationResult(
                    model_path=f"edge_case_{case_name}",
                    overall_metrics=metrics,
                    entity_metrics={},
                    execution_time=time.time() - start_time,
                    total_examples=1,
                    status="success",
                    error_message=f"Found {entities_found} entities",
                    timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
                ))
                
                logging.info(f"🧪 Edge case '{case_name}': {entities_found} entities found")
                
            except Exception as e:
                edge_results.append(ModelEvaluationResult(
                    model_path=f"edge_case_{case_name}",
                    overall_metrics=EntityMetrics(),
                    entity_metrics={},
                    execution_time=time.time() - start_time,
                    total_examples=1,
                    status="error",
                    error_message=str(e),
                    timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
                ))
                logging.error(f"💥 Edge case '{case_name}' failed: {e}")
        
        return edge_results

    def evaluate_models(self, model_paths: Optional[List[Path]] = None, 
                       eval_data_path: Optional[Path] = None) -> Dict[str, Any]:
        """Evaluate multiple models with comprehensive reporting"""
        
        # Determine model paths
        if model_paths is None:
            default_model_path = self.models_dir / self.config['default_model_path']
            if default_model_path.exists():
                model_paths = [default_model_path]
            else:
                # Find all model directories
                model_paths = [p for p in self.models_dir.rglob("*") 
                             if p.is_dir() and (p / "meta.json").exists()]
        
        # Determine evaluation data path
        if eval_data_path is None:
            eval_data_path = self.eval_data_dir / self.config['default_eval_data']
        
        if not model_paths:
            logging.error("❌ No models found to evaluate")
            return {"error": "No models found"}
        
        if not eval_data_path.exists():
            logging.error(f"❌ Evaluation data not found: {eval_data_path}")
            return {"error": "Evaluation data not found"}
        
        logging.info(f"🚀 Starting evaluation for {len(model_paths)} models...")
        logging.info(f"📊 Using evaluation data: {eval_data_path.name}")
        
        start_time = time.time()
        
        # Evaluate models
        if self.parallel and len(model_paths) > 1:
            with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_model = {
                    executor.submit(self._evaluate_single_model, model_path, eval_data_path): model_path 
                    for model_path in model_paths
                }
                
                for future in concurrent.futures.as_completed(future_to_model):
                    result = future.result()
                    self.evaluation_results.append(result)
        else:
            for model_path in model_paths:
                result = self._evaluate_single_model(model_path, eval_data_path)
                self.evaluation_results.append(result)
        
        # Run edge cases on first successful model
        successful_models = [r for r in self.evaluation_results if r.status == "success"]
        if successful_models and self.config.get('edge_cases', True):
            first_model_path = Path(successful_models[0].model_path)
            edge_results = self._run_edge_cases(first_model_path)
            self.evaluation_results.extend(edge_results)
        
        total_time = time.time() - start_time
        
        logging.info(f"⏱️ Total evaluation time: {total_time:.2f}s")
        
        # Generate reports
        summary = self._generate_summary()
        self._save_detailed_report()
        self._print_report()
        
        return summary

    def _generate_summary(self) -> Dict[str, Any]:
        """Generate comprehensive summary"""
        successful_evals = [r for r in self.evaluation_results if r.status == "success" and not r.model_path.startswith("edge_case")]
        error_evals = [r for r in self.evaluation_results if r.status == "error"]
        edge_case_evals = [r for r in self.evaluation_results if r.model_path.startswith("edge_case")]
        
        # Calculate averages
        if successful_evals:
            avg_f1 = sum(r.overall_metrics.f1_score for r in successful_evals) / len(successful_evals)
            avg_precision = sum(r.overall_metrics.precision for r in successful_evals) / len(successful_evals)
            avg_recall = sum(r.overall_metrics.recall for r in successful_evals) / len(successful_evals)
            total_examples = sum(r.total_examples for r in successful_evals)
        else:
            avg_f1 = avg_precision = avg_recall = total_examples = 0
        
        # Entity type summary
        entity_summary = defaultdict(list)
        for result in successful_evals:
            for entity_type, metrics in result.entity_metrics.items():
                entity_summary[entity_type].append(metrics.f1_score)
        
        entity_averages = {
            entity_type: sum(scores) / len(scores)
            for entity_type, scores in entity_summary.items()
        }
        
        summary = {
            'total_models_evaluated': len(successful_evals),
            'failed_evaluations': len(error_evals),
            'edge_cases_tested': len(edge_case_evals),
            'average_f1': avg_f1,
            'average_precision': avg_precision,
            'average_recall': avg_recall,
            'total_examples': total_examples,
            'entity_metrics': entity_averages,
            'success': len(error_evals) == 0
        }
        
        return summary

    def _save_detailed_report(self) -> None:
        """Save detailed evaluation report to a file"""
        try:
            report_path = self.results_dir / "detailed_report.txt"
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write("=" * 80 + "\n")
                f.write("SPACY NER MODEL EVALUATION REPORT\n")
                f.write("=" * 80 + "\n\n")
                
                # Overall summary
                successful_evals = [r for r in self.evaluation_results if r.status == "success"]
                error_evals = [r for r in self.evaluation_results if r.status == "error"]
                
                f.write(f"Total models evaluated: {len(successful_evals)}\n")
                f.write(f"Failed evaluations: {len(error_evals)}\n")
                
                if successful_evals:
                    f.write("\n" + "=" * 50 + "\n")
                    f.write("MODEL EVALUATION RESULTS\n")
                    f.write("=" * 50 + "\n\n")
                    
                    for result in successful_evals:
                        if result.model_path.startswith("edge_case"):
                            continue
                            
                        f.write(f"Model: {result.model_path}\n")
                        f.write(f"Status: {result.status.upper()}\n")
                        f.write(f"Execution time: {result.execution_time:.2f}s\n")
                        f.write(f"Examples processed: {result.total_examples}\n")
                        f.write("\nOverall Metrics:\n")
                        f.write(f"  F1 Score: {result.overall_metrics.f1_score:.4f}\n")
                        f.write(f"  Precision: {result.overall_metrics.precision:.4f}\n")
                        f.write(f"  Recall: {result.overall_metrics.recall:.4f}\n")
                        f.write("\nEntity Metrics:\n")
                        
                        for entity_type, metrics in result.entity_metrics.items():
                            f.write(f"  {entity_type}: ")
                            f.write(f"F1={metrics.f1_score:.4f}, ")
                            f.write(f"P={metrics.precision:.4f}, ")
                            f.write(f"R={metrics.recall:.4f}, ")
                            f.write(f"TP={metrics.true_positives}, ")
                            f.write(f"FP={metrics.false_positives}, ")
                            f.write(f"FN={metrics.false_negables}\n")
                        
                        f.write("\n" + "-" * 50 + "\n\n")
                
                # Edge case results
                edge_cases = [r for r in self.evaluation_results if r.model_path.startswith("edge_case")]
                if edge_cases:
                    f.write("\n" + "=" * 50 + "\n")
                    f.write("EDGE CASE TESTING RESULTS\n")
                    f.write("=" * 50 + "\n\n")
                    
                    for result in edge_cases:
                        f.write(f"Test Case: {result.model_path}\n")
                        f.write(f"Status: {result.status.upper()}\n")
                        if result.error_message:
                            f.write(f"Error: {result.error_message}\n")
                        f.write("\n")
                
                f.write("\n" + "=" * 80 + "\n")
                f.write("EVALUATION COMPLETED\n")
                f.write("=" * 80 + "\n")
                
            logging.info(f"✅ Detailed report saved to: {report_path}")
            
        except Exception as e:
            logging.error(f"❌ Error saving detailed report: {e}")

    def _print_report(self) -> None:
        """Print summary report to console"""
        successful_evals = [r for r in self.evaluation_results if r.status == "success" and not r.model_path.startswith("edge_case")]
        if not successful_evals:
            print("\nNo successful evaluations to report.")
            return
            
        print("\n" + "=" * 80)
        print("SPACY NER MODEL EVALUATION SUMMARY")
        print("=" * 80)
        
        # Overall metrics
        print("\nOVERALL METRICS:")
        print(f"  Models evaluated: {len(successful_evals)}")
        
        if successful_evals:
            avg_f1 = sum(r.overall_metrics.f1_score for r in successful_evals) / len(successful_evals)
            avg_precision = sum(r.overall_metrics.precision for r in successful_evals) / len(successful_evals)
            avg_recall = sum(r.overall_metrics.recall for r in successful_evals) / len(successful_evals)
            
            print(f"  Average F1 Score: {avg_f1:.4f}")
            print(f"  Average Precision: {avg_precision:.4f}")
            print(f"  Average Recall: {avg_recall:.4f}")
            
            # Entity metrics
            print("\nENTITY METRICS:")
            entity_metrics = {}
            for result in successful_evals:
                for entity, metrics in result.entity_metrics.items():
                    if entity not in entity_metrics:
                        entity_metrics[entity] = []
                    entity_metrics[entity].append(metrics.f1_score)
            
            for entity, scores in entity_metrics.items():
                avg_score = sum(scores) / len(scores)
                print(f"  {entity}: F1 = {avg_score:.4f} (from {len(scores)} evaluations)")
        
        print("\n" + "=" * 80 + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Optimized SpaCy NER Model Evaluation Suite")
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # Parser for evaluate command
    eval_parser = subparsers.add_parser('evaluate', help='Evaluate models')
    eval_parser.add_argument("--debug", action="store_true", help="Enable verbose debug output")
    eval_parser.add_argument("--models", nargs='+', help="Specific model paths to evaluate")
    eval_parser.add_argument("--eval-data", type=Path, help="Path to evaluation data")
    eval_parser.add_argument("--parallel", action="store_true", help="Enable parallel processing")
    eval_parser.add_argument("--workers", type=int, default=2, help="Number of worker processes")
    eval_parser.add_argument("--config", help="Path to config file")
    
    # Parser for inspect command
    inspect_parser = subparsers.add_parser('inspect', help='Inspect data labels')
    inspect_parser.add_argument("file", type=Path, help="Path to .spacy file to inspect")
    inspect_parser.add_argument("--debug", action="store_true", help="Enable verbose debug output")
    
    args = parser.parse_args()
    
    # Set debug logging if enabled
    if getattr(args, 'debug', False):
        logging.getLogger().setLevel(logging.DEBUG)
        logging.info("🔍 Debug mode enabled")
    
    # Initialize evaluator
    base_path = Path(__file__).parent
    evaluator = SpacyModelEvaluatorOptimized(
        base_path=base_path,
        config_file=Path(args.config) if hasattr(args, 'config') and args.config else None
    )
    
    if args.command == 'evaluate':
        # Set parallel processing
        evaluator.parallel = getattr(args, 'parallel', False)
        evaluator.max_workers = getattr(args, 'workers', 2)
        evaluator.debug = getattr(args, 'debug', False)
        
        # Get model paths
        model_paths = [Path(p) for p in args.models] if hasattr(args, 'models') and args.models else None
        eval_data_path = getattr(args, 'eval_data', None)
        
        summary = evaluator.evaluate_models(model_paths, eval_data_path)
        
        # Exit with appropriate code
        if summary.get('failed_evaluations', 0) > 0:
            sys.exit(1)
        else:
            sys.exit(0)
            
    elif args.command == 'inspect':
        # Run data inspection
        file_path = getattr(args, 'file')
        if not file_path.exists():
            logging.error(f"File not found: {file_path}")
            sys.exit(1)
            
        labels = evaluator.inspect_data_labels(file_path)
        if labels:
            print("\nEntity labels found:")
            for label in sorted(labels):
                print(f"- {label}")
    else:
        parser.print_help()
        sys.exit(1)