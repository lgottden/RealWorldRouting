import os
import pickle
import time
import math
from heapq import heappush, heappop


def landmark_distance(node1, node2,):

    #Gets a minimum value to use as the heuristic for A*
    #using triangle inequality and landmarks
    best = 0.0
    for d_u, d_goal in zip(node1, node2):
        if math.isfinite(d_u) and math.isfinite(d_goal):
            diff = d_u - d_goal
            if diff > best:
                best = diff
    return best


#Takes a graph, a start and end node
#Returns distance, the route from start to goal in a list,
#the number of explored nodes, the order of nodes explored,
#time to run the algorithm in seconds, order of explored edges
def ALT(graph,start,goal,landmarks,*,scale=0.995):

    if not(start in graph):
        raise ValueError("Start does not appear in the graph")
    elif not(goal in graph):
        raise ValueError("Goal does not appear in the graph")
    else:
        if start == goal:
            return 0, [start], 1, [start], 0.0



        #get order of explored nodes
        order_nodes = []
        order_edges = []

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
        f_score.update({start:scale * landmark_distance(landmarks.get(start),landmarks.get(goal))})

        start_time = time.time()

        #Scan through neighbors until goal found
        while open_set:
            cost, node = heappop(open_set)

            if cost > f_score.get(node, float('inf')):
                continue

            order_nodes.append(node)

            if node == goal:
                break

            for neigh in graph.neighbors(node):
                #multiple edges can exist between two nodes
                #find the minimum distances between any two
                length = float('inf')
                order_edges.append((node,neigh))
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
                                    scale * landmark_distance(landmarks.get(neigh),landmarks.get(goal))})
                    heappush(open_set,(f_score.get(neigh),neigh))




        #find the route if one exists
        route = []
        if goal in parent:
            route.append(goal)
            while route[0] != start:
                route.insert(0,parent.get(route[0]))

        return dist.get(goal,float('inf')),route,len(order_nodes),order_nodes,time.time()-start_time,order_edges


#Quick tests
if __name__ == "__main__":

    #Read in the graph
    script_dir = os.path.abspath(os.getcwd())
    local_file = os.path.join(script_dir, "data", "bloomington.pkl")
    graph = pickle.load(open(local_file, 'rb'))
    local_file = os.path.join(script_dir, "data", "landmark_distance.pkl")
    landmarks = pickle.load(open(local_file, 'rb'))

    #Random start and goal
    start = 180617227
    goal = 6324486328

    print(ALT(graph,start,goal,landmarks))
