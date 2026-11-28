import os
import pickle
import osmnx as ox
import time
import math
from heapq import heappush, heappop


def distance(node1, node2):

    x_dist = (node1.get('x') - node2.get('x'))**2
    y_dist = (node1.get('y') - node2.get('y'))**2
    dist = math.sqrt(x_dist + y_dist) * 0.995
    return dist

#Takes a graph, a start and end node
#Returns distance, the route from start to goal in a list,
#the number of explored nodes, the order of nodes explored,
#and time to run the algorithm in seconds
def A_Star(graph,start,goal):

    #Check if start and goal are in graph
    if not(start in graph):
        raise ValueError("Start does not appear in the graph")
    elif not(goal in graph):
        raise ValueError("Goal does not appear in the graph")
    else:
        #get order of explored nodes
        order = []

        #The priority queue
        open_set = []
        heappush(open_set,(0,start))

        #dict for parents
        parent = {}

        #dict for distance
        dist = {}
        dist.update({start:0})

        #dict for f_score
        #distance + heuristic 
        f_score = {}
        f_score.update({start:distance(graph.nodes[start],graph.nodes[goal])})

        start_time = time.time()

        #Scan through neighbors until goal found
        while open_set:
            cost, node = heappop(open_set)

            if cost > f_score.get(node, float('inf')):
                continue
            
            order.append(node)

            if node == goal:
                break

            for neigh in graph.neighbors(node):
                #multiple edges can exist between two nodes
                #find the minimum distances between any two
                length = float('inf')
                edges = graph.get_edge_data(node,neigh)
                for edge in edges.values():
                    length_edge = edge.get("length")
                    if length > length_edge:
                        length = length_edge

                temp_dist = dist.get(node, float('inf')) + length
                if dist.get(neigh,float('inf')) > temp_dist:
                    dist.update({neigh: temp_dist})
                    parent.update({neigh:node})
                    f_score.update({neigh:temp_dist +
                                    distance(graph.nodes[neigh],graph.nodes[goal])})
                    heappush(open_set,(f_score.get(neigh),neigh))
                



        #find the route if one exists
        route = []
        if parent.get(goal):
            route.append(goal)
            while route[0] != start:
                route.insert(0,parent.get(route[0]))

        return dist.get(goal,float('inf')),route,len(order),order,time.time()-start_time,


#Quick tests
if __name__ == "__main__":

    #Read in the graph
    script_dir = os.path.abspath(os.getcwd())
    local_file = os.path.join(script_dir, "data", "bloomington.pkl")
    graph = pickle.load(open(local_file, 'rb'))

    #Random start and goal
    start = 180617227
    goal = 6324486328
    print(A_Star(graph,start,goal))