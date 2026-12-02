import os
import pickle
from a_star import A_Star
import time

script_dir = os.path.abspath(os.getcwd())
local_file = os.path.join(script_dir, "data", "bloomington.pkl")
output_pickle = os.path.join(script_dir, "data", "landmark_distance.pkl")
graph = pickle.load(open(local_file, 'rb'))


landmarks = [180589169,1012314540]
landmark_dist = {}

start = time.time()
i=0
for node in graph.nodes:
    tmp = []
    for landmark in landmarks:
        tmp.append(A_Star(graph,node,landmark)[0])
    print(i)
    i+=1
    landmark_dist.update({node:tmp})

with open(output_pickle, "wb") as f:
    pickle.dump(landmark_dist, f)

#Time to run: 5024.262 seconds
print(time.time()-start)