import math
from .genome import Genome
class Organism:
    def __init__(self,genome,organism_id):
        genome.validate(); self.genome=genome; self.id=organism_id; self.age=0; self.energy=100.0; self.fitness=None; self.metrics={}; self.phenotype=self._develop()
    def _develop(self):
        return [{"index":i,"morphogen":(i+1)/self.genome.hidden_units,"input":self.genome.input_weights[i][0],"bias":self.genome.hidden_bias[i],"output":self.genome.output_weights[i]} for i in range(self.genome.hidden_units)]
    def _act(self,x):
        if self.genome.activation=="relu": return max(0.0,x)
        if self.genome.activation=="sine": return math.sin(max(-20,min(20,x)))
        return math.tanh(max(-20,min(20,x)))
    def predict(self,x): return self.genome.output_bias+sum(c["output"]*self._act(c["input"]*x+c["bias"]) for c in self.phenotype)
    def train(self,samples,epochs=12):
        lr=self.genome.learning_rate
        for _ in range(max(1,min(epochs,100))):
            for x,target in samples:
                z=[c["input"]*x+c["bias"] for c in self.phenotype]; h=[self._act(v) for v in z]
                pred=self.genome.output_bias+sum(c["output"]*v for c,v in zip(self.phenotype,h)); err=max(-4,min(4,pred-target)); old=[c["output"] for c in self.phenotype]
                self.genome.output_bias-=lr*err
                for i,c in enumerate(self.phenotype):
                    deriv=(1.0 if z[i]>0 else 0.0) if self.genome.activation=="relu" else (math.cos(z[i]) if self.genome.activation=="sine" else 1-h[i]**2)
                    grad=err*old[i]*deriv; c["output"]-=lr*err*h[i]; c["input"]-=lr*grad*x; c["bias"]-=lr*grad
                    self.genome.input_weights[i][0]=c["input"]; self.genome.hidden_bias[i]=c["bias"]; self.genome.output_weights[i]=c["output"]
        loss=sum((self.predict(x)-y)**2 for x,y in samples)/max(1,len(samples)); self.age+=epochs
        cost=epochs*len(samples)*(self.genome.hidden_units*6+4)*.0008; self.energy=max(0,self.energy-cost)
        self.metrics={"loss":loss,"energy_spent":cost,"parameters":self.parameter_count}; return loss
    @property
    def parameter_count(self): return self.genome.hidden_units*3+1
    def to_dict(self): return {"id":self.id,"genome":self.genome.to_dict(),"age":self.age,"energy":round(self.energy,4),"fitness":self.fitness,"metrics":self.metrics}
