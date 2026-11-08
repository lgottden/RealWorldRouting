import os
import pickle
import osmnx as ox
import matplotlib.pyplot as plt

script_dir = os.path.dirname(os.path.abspath(__file__))
local_file = os.path.join(script_dir, "bloomington.osm")

graph = ox.graph_from_xml(local_file)
graph = ox.project_graph(graph)

output_graphml = os.path.join(script_dir, "bloomington.graphml")
output_pickle = os.path.join(script_dir, "bloomington.pkl")

ox.save_graphml(graph, output_graphml)
with open(output_pickle, "wb") as f:
    pickle.dump(graph, f)

print(f"Graph generated with {len(graph.nodes)} nodes")

graph = ox.load_graphml(output_graphml)

print("Plotting the Bloomington road network")

fig, ax = ox.plot_graph(
    graph, 
    node_color="red", 
    node_size=5, 
    edge_color="#cccccc", 
    edge_linewidth=1,
    show=False,
    close=False
)

plt.show()
