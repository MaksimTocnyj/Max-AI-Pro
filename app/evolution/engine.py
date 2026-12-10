import json, math, random, uuid
from .genome import Genome
from .organism import Organism
class EvolutionEngine:
    POPULATION=12
    def __init__(self,db_connect,seed=7319): self.connect=db_connect; self.rng=random.Random(seed)
    def init_db(self):
        with self.connect() as c:
            c.execute("CREATE TABLE IF NOT EXISTS evolution_organisms (id TEXT PRIMARY KEY,genome_json TEXT NOT NULL,generation INTEGER NOT NULL,fitness REAL,energy REAL NOT NULL,metrics_json TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
            c.execute("CREATE TABLE IF NOT EXISTS evolution_runs (id INTEGER PRIMARY KEY AUTOINCREMENT,generation INTEGER NOT NULL,population_size INTEGER NOT NULL,best_fitness REAL NOT NULL,mean_fitness REAL NOT NULL,diversity REAL NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    def population(self):
        with self.connect() as c: rows=c.execute("SELECT * FROM evolution_organisms ORDER BY fitness DESC").fetchall()
        out=[]
        for r in rows:
            o=Organism(Genome.from_dict(json.loads(r["genome_json"])),r["id"]); o.fitness=r["fitness"]; o.energy=r["energy"]; o.metrics=json.loads(r["metrics_json"]); out.append(o)
        return out
    @staticmethod
    def task(x): return .65*math.sin(2.2*x)+.25*math.sin(5.1*x)+.1*x
    def seed(self):
        if self.population(): return {"created":0,"population":len(self.population())}
        people=[Organism(Genome.founder(self.rng),str(uuid.uuid4())) for _ in range(self.POPULATION)]; self._save(people); return {"created":len(people),"population":len(people),"generation":0}
    def _save(self,people):
        with self.connect() as c:
            c.execute("DELETE FROM evolution_organisms")
            for o in people: c.execute("INSERT OR REPLACE INTO evolution_organisms(id,genome_json,generation,fitness,energy,metrics_json) VALUES(?,?,?,?,?,?)",(o.id,json.dumps(o.genome.to_dict()),o.genome.generation,o.fitness,o.energy,json.dumps(o.metrics)))
    def _tournament(self,people): return max(self.rng.sample(people,min(3,len(people))),key=lambda x:x.fitness)
    def step(self,epochs=12):
        people=self.population()
        if len(people)<2: self.seed(); people=self.population()
        points=[-1+2*i/30 for i in range(31)]; train=[(x,self.task(x)) for x in points[::2]]; valid=[(x,self.task(x)) for x in points[1::2]]
        for o in people:
            o.train(train,epochs); loss=sum((o.predict(x)-y)**2 for x,y in valid)/len(valid); complexity=o.parameter_count/100; energy=(100-o.energy)/100
            o.fitness=1/(1+loss)-.04*complexity-.03*energy; o.metrics.update({"validation_loss":loss,"fitness":o.fitness})
        people.sort(key=lambda x:x.fitness,reverse=True); next_gen=[]
        for p in people[:2]:
            clone=Organism(Genome.from_dict(p.genome.to_dict()),str(uuid.uuid4())); clone.energy=p.energy; clone.fitness=p.fitness; clone.metrics=dict(p.metrics); next_gen.append(clone)
        while len(next_gen)<self.POPULATION:
            a=self._tournament(people); b=self._tournament(people); g=Genome.crossover(a.genome,b.genome,self.rng) if self.rng.random()<.45 else Genome.from_dict(a.genome.to_dict()); child=Organism(g.mutated(self.rng),str(uuid.uuid4())); child.fitness=a.fitness; child.metrics={"inherited_fitness":a.fitness}; next_gen.append(child)
        self._save(next_gen); generation=max(p.genome.generation for p in people)+1
        pairs=[abs(a.genome.hidden_units-b.genome.hidden_units)+(a.genome.activation!=b.genome.activation) for i,a in enumerate(people) for b in people[i+1:]]; diversity=sum(pairs)/max(1,len(pairs))
        with self.connect() as c: c.execute("INSERT INTO evolution_runs(generation,population_size,best_fitness,mean_fitness,diversity) VALUES(?,?,?,?,?)",(generation,len(people),people[0].fitness,sum(p.fitness for p in people)/len(people),diversity))
        return {"generation":generation,"population":len(next_gen),"best":people[0].to_dict(),"mean_fitness":sum(p.fitness for p in people)/len(people),"diversity":diversity,"note":"Experimental scalar-task evolution; this does not train Max AI language-model weights."}
    def status(self):
        people=self.population()
        with self.connect() as c: runs=[dict(r) for r in c.execute("SELECT * FROM evolution_runs ORDER BY id DESC LIMIT 20").fetchall()]
        return {"population":len(people),"best":people[0].to_dict() if people else None,"runs":runs}
