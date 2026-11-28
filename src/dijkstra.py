import os
import pickle
import time
from heapq import heappush, heappop



#Takes a graph, a start and end node
#Returns distance, the route from start to goal in a list,
#the number of explored nodes, the order of nodes explored,
#and time to run the algorithm in seconds
def Dijkstra(graph,start,goal):

    #Check if start and goal are in graph
    if not(start in graph):
        raise ValueError("Start does not appear in the graph")
    elif not(goal in graph):
        raise ValueError("Goal does not appear in the graph")
    else:
        if start == goal:
            return 0, [start], 1, [start], 0.0

        #Store distance to each node
        dist = {}
        dist.update({start: 0})

        

        #Set up priority queue
        pq = []
        heappush(pq,(0,start))

        #List for order of explored verticies
        order = []
        #list parents of each node in the route
        #initialize start to no parent
        parent ={}
        parent.update({start: 0})

        start_time = time.time()
        #Run Dijkstras algorithm
        while pq:

            #Get the cheapest node to visit
            cost, node = heappop(pq)
            order.append(node)

            #End if node is the goal
            if node == goal:
                break

            #Ensure the noode is cheaper than any other path found
            if cost > dist[node]:
                continue

            #Heart of Djikstra
            #check neighboring nodes
            for neigh in graph.neighbors(node):

                #multiple edges can exist between two nodes
                #find the minimum distances between any two
                length = float('inf')
                edges = graph.get_edge_data(node,neigh)
                for edge in edges.values():
                    length_edge = edge.get("length")
                    if length > length_edge:
                        length = length_edge
                

                #If cheaper path to neigh found
                #update the distance, and add to parent and pq
                current_cost = dist.get(neigh,float('inf'))
                if current_cost > cost + length:
                    dist.update({neigh: cost + length})
                    parent.update({neigh:node})
                    heappush(pq,(dist.get(neigh),neigh))

        #find the route if one exists
        route = []
        if goal in parent:
            route.append(goal)
            while route[0] != start:
                route.insert(0,parent.get(route[0]))

        return dist.get(goal, float('inf')), route, len(order), order, time.time() - start_time


#Quick tests
if __name__ == "__main__":

    #Read in the graph
    script_dir = os.path.abspath(os.getcwd())
    local_file = os.path.join(script_dir, "data", "bloomington.pkl")
    graph = pickle.load(open(local_file, 'rb'))

    #Random start and goal
    start = 180617227
    goal = 6324486328
    print(Dijkstra(graph,start,goal))