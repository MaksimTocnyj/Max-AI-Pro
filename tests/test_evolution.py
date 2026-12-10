import random
import sqlite3
import unittest
from app.evolution.genome import Genome
from app.evolution.engine import EvolutionEngine

class EvolutionTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.db.row_factory=sqlite3.Row
        self.engine=EvolutionEngine(lambda:self.db,seed=17)
        self.engine.init_db()
    def test_genome_mutation_preserves_valid_shape(self):
        rng=random.Random(3); genome=Genome.founder(rng)
        for _ in range(50): genome=genome.mutated(rng); genome.validate()
    def test_seed_and_one_generation(self):
        result=self.engine.seed()
        self.assertEqual(result["population"],12)
        evolved=self.engine.step(epochs=2)
        self.assertEqual(evolved["population"],12)
        self.assertIsNotNone(evolved["best"]["fitness"])
        self.assertEqual(self.engine.status()["population"],12)
    def tearDown(self): self.db.close()

if __name__=="__main__": unittest.main()
