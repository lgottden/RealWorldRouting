import os
import pickle
import osmnx as ox
import time
from heapq import heappush, heappop



#Takes a graph, a start and end node
#Returns distance, the route from start to goal in a list,
#the number of explored nodes, the order of nodes explored,
#and time to run the algorithm in seconds
def Bidi_Dijkstra(graph,start,goal):

    #Check if start and goal are in graph
    if not(start in graph):
        raise ValueError("Start does not appear in the graph")
    elif not(goal in graph):
        raise ValueError("Goal does not appear in the graph")
    else:
        #Maintain 2 of most structures, 
        #one for forward search and one for backwards

        #Store distance to each node
        dist_for = {}
        dist_for.update({start: 0})

        dist_back = {}
        dist_back.update({goal: 0})

        

        #Set up priority queue
        pq_for = []
        heappush(pq_for,(0,start))

        pq_back = []
        heappush(pq_back,(0,goal))

        #List for order of explored verticies
        order = []

        #list parents of each node in the route
        #initialize start to no parent
        parent_for ={}
        parent_for.update({start: 0})
        parent_back ={}
        parent_back.update({goal: 0})

        start_time = time.time()


        #checks for the final distance and node where the 
        #directions meet
        max_dist = float('inf')
        meetnode = None

        #If start and goal are equal return 
        if start == goal:
            return 0,[],1,[start],time.time()-start_time,

        #Run BiDirectional Dijkstras algorithm
        while pq_for and pq_for:

            
            cost_for, node_for = heappop(pq_for)
            order.append(node_for)
            cost_back, node_back = heappop(pq_back)
            order.append(node_back)

            #Heart of Djikstra
            #check neighboring nodes
            for neigh in graph.neighbors(node_for):

                #multiple edges can exist between two nodes
                #find the minimum distances between any two
                length = float('inf')
                edges = graph.get_edge_data(node_for,neigh)
                for edge in edges.values():
                    length_edge = edge.get("length")
                    if length > length_edge:
                        length = length_edge
                

                #If cheaper path to neigh found
                #update the distance, and add to parent and pq
                current_cost = dist_for.get(neigh,float('inf'))
                if current_cost > cost_for + length:
                    dist_for.update({neigh: cost_for + length})
                    parent_for.update({neigh:node_for})
                    heappush(pq_for,(dist_for.get(neigh),neigh))

                #Check if the current neigh is in both and cheaper than current max_dist
                if neigh in dist_back and dist_for[node_for] + length + dist_back[neigh] < max_dist:
                    meetnode = neigh
                    max_dist = dist_for[node_for] + length + dist_back[neigh]


            #using graph.predecessors means the graph does not need to be reversed
            for neigh in graph.predecessors(node_back):
            
                #multiple edges can exist between two nodes
                #find the minimum distances between any two
                length = float('inf')
                edges = graph.get_edge_data(neigh,node_back)
                for edge in edges.values():
                    length_edge = edge.get("length")
                    if length > length_edge:
                        length = length_edge
                            
            
                #If cheaper path to neigh found
                #update the distance, and add to parent and pq
                current_cost = dist_back.get(neigh,float('inf'))
                if current_cost > cost_back + length:
                    dist_back.update({neigh: cost_back + length})
                    parent_back.update({neigh:node_back})
                    heappush(pq_back,(dist_back.get(neigh),neigh))

                #Check if the current neigh is in both and cheaper than current max_dist
                if neigh in dist_for and dist_back[node_back] + length + dist_for[neigh] < max_dist:
                    meetnode = neigh                
                    max_dist = dist_back[node_back] + length + dist_for[neigh]

            #end condition
            if dist_for[node_for] + dist_back[node_back] >= max_dist:
                 break

    
        # find the route if one exists
        route = []
        if meetnode != None:
            route.append(meetnode)
            while route[0] != start:
                route.insert(0,parent_for.get(route[0]))

            while route[-1] != goal:
                 route.append(parent_back.get(route[-1]))



        return max_dist,route,len(order),order,time.time()-start_time,


#Quick tests
if __name__ == "__main__":

    #Read in the graph
    script_dir = os.path.abspath(os.getcwd())
    local_file = os.path.join(script_dir, "data", "bloomington.pkl")
    graph = pickle.load(open(local_file, 'rb'))

    #Random start and goal
    start = 180617227
    goal = 6324486328
    print(Bidi_Dijkstra(graph,start,goal))