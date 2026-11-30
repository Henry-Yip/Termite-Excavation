import numpy as np
import cv2
import skimage as ski
from skimage.morphology import skeletonize
import sknw
import networkx as nx
import csv
import zlib
from pathlib import Path

def Stable_norm(coords): #np.linalg.norm() seemed unstable for unknown reason
    coordsx,coordsy=coords
    return np.sqrt((coordsx)**2+(coordsy)**2)

# Helper function: uses 1.5 * SUPER_PIXEL_SIZE tolerance and closest-chamber tie-breaking
def get_point_chamber(px, py, chambers_expanded, max_dist):
    # Fast path: pixel is directly inside a chamber block
    if 0 <= px < chambers_expanded.shape[0] and 0 <= py < chambers_expanded.shape[1]:
        direct_id = int(chambers_expanded[px, py])
        if direct_id > 0:
            return direct_id
            
    # Search window up to max_dist away
    pad = int(np.ceil(max_dist))
    min_x = max(0, px - pad)
    max_x = min(chambers_expanded.shape[0], px + pad + 1)
    min_y = max(0, py - pad)
    max_y = min(chambers_expanded.shape[1], py + pad + 1)
    
    local_region = chambers_expanded[min_x:max_x, min_y:max_y]
    unique_chambers = np.unique(local_region[local_region > 0])
    
    if len(unique_chambers) == 0:
        return 0
    if len(unique_chambers) == 1:
        return int(unique_chambers[0])
        
    # Tie breaker: which chamber is closest to (px, py) in the local window?
    best_id = 0
    best_dist = max_dist + 1
    
    # Local coordinates of the center point within the slice
    cx, cy = px - min_x, py - min_y
    for c_id in unique_chambers:
        coords = np.argwhere(local_region == c_id)
        if len(coords) == 0: continue
        # Chebyshev distance (max(|dx|, |dy|))
        dists = np.max(np.abs(coords - np.array([cx, cy])), axis=1) 
        min_d = np.min(dists)
        if min_d <= max_dist and min_d < best_dist:
            best_dist = min_d
            best_id = int(c_id)
            
    return best_id

# Helper function: checks if any point along a path goes significantly outside target_chamber
def path_leaves_chamber(pts, target_chamber, chambers_expanded, SUPER_PIXEL_SIZE):
    if target_chamber == 0 or len(pts) == 0:
        return False
    # Use 2.0 tolerance so paths hugging the walls aren't falsely flagged as outside
    tol = 2.0 * SUPER_PIXEL_SIZE
    for pt in pts:
        px, py = int(round(pt[0])), int(round(pt[1]))
        if get_point_chamber(px, py, chambers_expanded, max_dist=tol) != target_chamber:
            return True
    return False

def get_image(FILEPATH,SUPER_PIXEL_SIZE):
    #load the image
    image = cv2.imread(FILEPATH)[:,:,0]

    # Downsample the image (remove superpxels)
    x_vals=np.arange(0,len(image[0]),SUPER_PIXEL_SIZE)
    y_vals=np.arange(0,len(image),SUPER_PIXEL_SIZE)
    image=image[np.ix_(y_vals,x_vals)]

    # Make the image binary
    image[image!=245]=0 #tunnels and ants
    image[image==245]=1 #walls
    return image

#accepts monochrome image (numpy array)
def get_graph(image,MIN_COLUMN_SIZE=2,SUPER_PIXEL_SIZE=2,CLEAN_LOOPS=True,MIN_LOOP_SIZE=3,CLEAN_TWO_EDGE_NODE=True):
    """
    Returns networkx multigraph containing nodes and edges. 
    Contains chamber ids and chamber sizes (graph.nodes[u]['chamber_size'] and graph.nodes[u]['chamber_id']).
    Edge lengths are accessible as the weights of an edge.
    """
    
    #remove small walls, diagonal connections will not count (otherwise, remove connectivity=1)
    objects = ski.measure.label(image,connectivity=1)
    image =np.sign(ski.morphology.remove_small_objects(objects, max_size=MIN_COLUMN_SIZE))

    #skeletonize inverted and expanded image (more stable)
    image_expanded=np.zeros((len(image)*SUPER_PIXEL_SIZE,len(image[0])*SUPER_PIXEL_SIZE))
    for yval in range(len(image)):
        for xval in range(len(image[0])):
            image_expanded[SUPER_PIXEL_SIZE*yval:SUPER_PIXEL_SIZE*yval+SUPER_PIXEL_SIZE,SUPER_PIXEL_SIZE*xval:SUPER_PIXEL_SIZE*xval+SUPER_PIXEL_SIZE]=image[yval,xval]
    skeleton = skeletonize(1-image_expanded).astype(np.uint16)

    # get the graph in networkx format
    graph = sknw.build_sknw(skeleton,multi=True)

    # 1. Obtain chambers using the cross kernel and block expansion
    kernel = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]).astype(np.uint8)
    chambers = cv2.dilate(image.astype(np.uint8), kernel, iterations=1)
    chambers = ski.measure.label(1 - chambers, connectivity=2)
    chamber_sizes = ski.measure.regionprops(chambers)

    # Expand coarse grid to high-res pixel space
    chambers_expanded = np.zeros((len(image) * SUPER_PIXEL_SIZE,len(image[0]) * SUPER_PIXEL_SIZE))
    for yval in range(len(image)):
        for xval in range(len(image[0])):
            chambers_expanded[
                SUPER_PIXEL_SIZE * yval : SUPER_PIXEL_SIZE * yval + SUPER_PIXEL_SIZE,
                SUPER_PIXEL_SIZE * xval : SUPER_PIXEL_SIZE * xval + SUPER_PIXEL_SIZE
            ] = chambers[yval, xval]

    # Map chamber label ID -> area
    chamber_area_map = {prop.label: prop.area for prop in chamber_sizes}

    # --- Pre-assign chamber areas and IDs using the helper ---
    for node in graph.nodes():
        cx, cy = graph.nodes[node]['o'].astype(int)
        c_label = get_point_chamber(cx, cy, chambers_expanded, max_dist=1.5 * SUPER_PIXEL_SIZE)
        
        if c_label > 0:
            graph.nodes[node]['chamber_id'] = c_label
            graph.nodes[node]['chamber_size'] = chamber_area_map.get(c_label, 0)
        else:
            graph.nodes[node]['chamber_id'] = 0
            graph.nodes[node]['chamber_size'] = 0

    # 2. Find edges for merging
    surviving_edges = []
    for u, v, k, data in graph.edges(keys=True, data=True):
        chamber_u = graph.nodes[u].get('chamber_id', 0)
        chamber_v = graph.nodes[v].get('chamber_id', 0)
        edge_weight = data.get('weight', len(data.get('pts', [])))
        
        # Merge if both nodes are in the same chamber
        if chamber_u != 0 and chamber_u == chamber_v:
            if not path_leaves_chamber(data.get('pts', []), chamber_u, chambers_expanded, SUPER_PIXEL_SIZE):
                surviving_edges.append((u, v))
                continue
                
        # Merge unassigned node (v) into adjacent chamber node (u) if distance is <= 1.5 superpixels
        if chamber_u != 0 and chamber_v == 0 and edge_weight <= 1.5 * SUPER_PIXEL_SIZE:
            if not path_leaves_chamber(data.get('pts', []), chamber_u, chambers_expanded, SUPER_PIXEL_SIZE):
                surviving_edges.append((u, v))
                continue
                
        # Merge unassigned node (u) into adjacent chamber node (v) if distance is <= 1.5 superpixels
        if chamber_v != 0 and chamber_u == 0 and edge_weight <= 1.5 * SUPER_PIXEL_SIZE:
            if not path_leaves_chamber(data.get('pts', []), chamber_v, chambers_expanded, SUPER_PIXEL_SIZE):
                surviving_edges.append((u, v))
                continue

    surviving_graph = nx.Graph()
    surviving_graph.add_edges_from(surviving_edges)

    # 3. Iteratively merge edges in surviving_graph and stitch paths
    while surviving_graph.number_of_edges() > 0:
        u, v = next(iter(surviving_graph.edges()))
        surviving_graph.remove_edge(u, v)

        if u not in graph or v not in graph or u == v:
            continue

        # Inherit chamber size AND ID
        u_size = graph.nodes[u].get('chamber_size', 0)
        v_size = graph.nodes[v].get('chamber_size', 0)
        
        # If u is the unassigned node and v is the chamber node, ensure u inherits v's chamber ID
        if graph.nodes[u].get('chamber_id', 0) == 0 and graph.nodes[v].get('chamber_id', 0) != 0:
            graph.nodes[u]['chamber_id'] = graph.nodes[v].get('chamber_id')
            graph.nodes[u]['chamber_size'] = v_size
        elif v_size > u_size:
            graph.nodes[u]['chamber_size'] = v_size
            graph.nodes[u]['chamber_id'] = graph.nodes[v].get('chamber_id', 0)

        target_chamber = graph.nodes[u].get('chamber_id', 0)
        coord_u = graph.nodes[u]['o']
        coord_v = graph.nodes[v]['o']

        # Handle all direct edges between u and v
        external_uv_loops = []
        if graph.has_edge(u, v):
            uv_edges = list(graph[u][v].items())
            
            # Separate internal chamber bridges from external tunnel loops
            internal_edges = [item for item in uv_edges if not path_leaves_chamber(item[1].get('pts', []), target_chamber, chambers_expanded, SUPER_PIXEL_SIZE)]
            external_uv_loops = [item[1] for item in uv_edges if path_leaves_chamber(item[1].get('pts', []), target_chamber, chambers_expanded, SUPER_PIXEL_SIZE)]

            # Pick the shortest internal edge as the bridge (fallback to shortest overall if needed)
            bridge_pool = internal_edges if internal_edges else uv_edges
            bridge_key, bridge_data = min(bridge_pool, key=lambda item: item[1].get('weight', len(item[1]['pts'])))
            
            bridge_pts = bridge_data['pts'].copy()
            bridge_weight = bridge_data.get('weight', 0)

            if Stable_norm(bridge_pts[0] - coord_u) > Stable_norm(bridge_pts[-1] - coord_u):
                bridge_pts = bridge_pts[::-1]

            # Remove all direct u-v edges (external ones will be re-added as self-loops on u)
            for k, _ in uv_edges:
                graph.remove_edge(u, v, key=k)
        else:
            bridge_pts = np.vstack([coord_u, coord_v])
            bridge_weight = Stable_norm(coord_u - coord_v)

        # Re-attach any direct u-v edges that went outside the chamber as self-loops on u
        for ext_data in external_uv_loops:
            pts = ext_data['pts'].copy()
            if Stable_norm(pts[0] - coord_v) > Stable_norm(pts[-1] - coord_v):
                pts = pts[::-1]
            
            loop_data = ext_data.copy()
            loop_data['pts'] = np.vstack([bridge_pts, pts])
            loop_data['weight'] = bridge_weight + ext_data.get('weight', 0)
            graph.add_edge(u, u, **loop_data)

        # Rewire external edges from v to u
        for _, neighbor, k, edge_data in list(graph.edges(v, keys=True, data=True)):
            if neighbor == v:
                continue

            pts = edge_data['pts'].copy()

            # If neighbor is u (from an earlier merge contraction), ONLY keep it if it leaves the chamber
            if neighbor == u and not path_leaves_chamber(pts, target_chamber, chambers_expanded, SUPER_PIXEL_SIZE):
                continue
            
            # Orient pts: v -> neighbor
            if Stable_norm(pts[0] - coord_v) > Stable_norm(pts[-1] - coord_v):
                pts = pts[::-1]

            # Stitch paths
            combined_pts = np.vstack([bridge_pts, pts])
            combined_weight = bridge_weight + edge_data.get('weight', 0)

            new_edge_data = edge_data.copy()
            new_edge_data['pts'] = combined_pts
            new_edge_data['weight'] = combined_weight

            graph.add_edge(u, neighbor, **new_edge_data)

        # Remove node v from the main graph
        graph.remove_node(v)

        # Contract v into u in surviving_graph
        if v in surviving_graph:
            for nbr in list(surviving_graph.neighbors(v)):
                if nbr != u:
                    surviving_graph.add_edge(u, nbr)
            surviving_graph.remove_node(v)

    #remove nodes with 2 edges if they are not in a chamber
    while CLEAN_TWO_EDGE_NODE:
        candidates = [
            n for n in graph.nodes()
            if graph.degree(n) == 2 and graph.nodes[n].get('chamber_id', 0) == 0
        ]
        
        if not candidates:
            break
            
        merged_any = False
        for node in candidates:
            # Re-verify degree in case a previous merge in this pass altered it
            if node not in graph or graph.degree(node) != 2:
                continue
                
            incident_edges = list(graph.edges(node, keys=True, data=True))
            if len(incident_edges) != 2:
                continue
                
            (_, u, k1, data1), (_, v, k2, data2) = incident_edges
            
            # Skip if this node is a standalone self-loop (u == node or v == node)
            if u == node or v == node:
                continue
                
            node_coord = graph.nodes[node]['o']
            pts1 = data1['pts'].copy()
            pts2 = data2['pts'].copy()
            
            # Orient pts1 so it runs: u -> node
            if Stable_norm(pts1[0] - node_coord) < Stable_norm(pts1[-1] - node_coord):
                pts1 = pts1[::-1]
                
            # Orient pts2 so it runs: node -> v
            if Stable_norm(pts2[-1] - node_coord) < Stable_norm(pts2[0] - node_coord):
                pts2 = pts2[::-1]
                
            # Stitch the paths (u -> node -> v) and sum weights
            combined_pts = np.vstack([pts1, pts2])
            combined_weight = data1.get('weight', 0) + data2.get('weight', 0)
            
            # Preserve any extra edge metadata from data1
            new_edge_data = data1.copy()
            new_edge_data['pts'] = combined_pts
            new_edge_data['weight'] = combined_weight
            
            # Add the bridged edge and remove the intermediate degree-2 node
            graph.add_edge(u, v, **new_edge_data)
            graph.remove_node(node)
            merged_any = True
            
        if not merged_any:
            break

    if CLEAN_LOOPS:
        # Clean up any residual self-loops in the main graph
        loops_to_remove = []
        for u, v, k, edge_data in graph.edges(keys=True, data=True):
            if u == v:
                # Calculate the length based on 'weight' or the number of pixels in 'pts'
                loop_length = edge_data.get('weight', len(edge_data.get('pts', [])))
                
                if loop_length < MIN_LOOP_SIZE*SUPER_PIXEL_SIZE:
                    loops_to_remove.append((u, v, k))
                    
        graph.remove_edges_from(loops_to_remove)

    return graph, image_expanded, chambers_expanded

def calculate_network_metrics(graph, SUPER_PIXEL_SIZE=1):
    """
    Calculates topological and spatial metrics for the ant gallery multigraph,
    inspired by Buhl et al. (2004).
    
    Args:
        graph: networkx MultiGraph output from get_graph()
        SUPER_PIXEL_SIZE: used to scale lengths back to original image scale 
                          (set to 1 if edges are already in the correct scale)
    
    Returns:
        Dictionary containing the computed metrics.
    """
    if graph.number_of_nodes() == 0:
        return {}

    num_nodes = graph.number_of_nodes()
    num_edges = graph.number_of_edges()

    # --- 1. Degree Metrics ---
    degrees = [graph.degree(n) for n in graph.nodes()]
    avg_degree = np.mean(degrees)
    
    degree_counts = {k: degrees.count(k) for k in set(degrees)}
    degree_distribution = {f"degree_{k}_frac": count / num_nodes for k, count in degree_counts.items()}

    # --- 2. Spatial / Length Metrics ---
    total_network_length = sum(
        data.get('weight', len(data.get('pts', []))) 
        for u, v, k, data in graph.edges(keys=True, data=True)
    ) / SUPER_PIXEL_SIZE
    
    avg_edge_length = total_network_length / num_edges if num_edges > 0 else 0

    # --- 3. Topological Completeness (Meshedness & Loops) ---
    faces = num_edges - num_nodes + 1
    max_faces = 2 * num_nodes - 5
    meshedness_coefficient = faces / max_faces if max_faces > 0 else 0

    num_self_loops = sum(1 for u, v, k in graph.edges(keys=True) if u == v)

    # --- 4. Chamber Metrics ---
    chamber_nodes = [
        (data.get('chamber_id'), data.get('chamber_size', 0)) 
        for n, data in graph.nodes(data=True) 
        if data.get('chamber_id', 0) != 0
    ]
    
    unique_chambers = {c_id: c_size for c_id, c_size in chamber_nodes}
    num_chambers = len(unique_chambers)
    total_chamber_area = sum(unique_chambers.values()) 
    avg_chamber_size = total_chamber_area / num_chambers if num_chambers > 0 else 0

    # --- 5. Centrality & Assortativity Metrics ---
    # Build a simple graph keeping the shortest scaled edge between node pairs (excluding self-loops)
    simple_g = nx.Graph()
    simple_g.add_nodes_from(graph.nodes())
    for u, v, data in graph.edges(data=True):
        if u == v:
            continue
        w = data.get('weight', len(data.get('pts', []))) / SUPER_PIXEL_SIZE
        if simple_g.has_edge(u, v):
            if w < simple_g[u][v]['weight']:
                simple_g[u][v]['weight'] = w
        else:
            simple_g.add_edge(u, v, weight=w)

    # Closeness & Betweenness (weighted by physical tunnel length)
    closeness = nx.closeness_centrality(simple_g, distance='weight')
    betweenness = nx.betweenness_centrality(simple_g, weight='weight', normalized=True)

    max_closeness = max(closeness.values()) if closeness else 0.0
    avg_closeness = float(np.mean(list(closeness.values()))) if closeness else 0.0
    max_betweenness = max(betweenness.values()) if betweenness else 0.0
    avg_betweenness = float(np.mean(list(betweenness.values()))) if betweenness else 0.0

    # Degree Assortativity (computed on the full multigraph; returns NaN if degree variance is 0)
    if num_edges > 0 and len(set(degrees)) > 1:
        assortativity = nx.degree_assortativity_coefficient(graph)
    else:
        assortativity = np.nan

    # Clustering Coefficient (computed on simple_g; MultiGraph is not supported by NetworkX)
    avg_clustering = nx.average_clustering(simple_g) if num_nodes > 0 else 0.0
    transitivity = nx.transitivity(simple_g) if num_nodes > 0 else 0.0

    # Compile metrics
    metrics = {
        "num_nodes": num_nodes,
        "num_edges": num_edges,
        "num_self_loops": num_self_loops,
        "avg_degree": avg_degree,
        "total_network_length": total_network_length,
        "avg_edge_length": avg_edge_length,
        "num_cycles_faces": faces,
        "meshedness_coefficient": meshedness_coefficient,
        "num_chambers": num_chambers,
        "total_chamber_area": total_chamber_area,
        "avg_chamber_area": avg_chamber_size,
        "max_closeness_centrality": max_closeness,
        "avg_closeness_centrality": avg_closeness,
        "max_betweenness_centrality": max_betweenness,
        "avg_betweenness_centrality": avg_betweenness,
        "degree_assortativity": assortativity,
        "avg_clustering_coefficient": avg_clustering,
        "global_clustering_transitivity": transitivity
    }
    
    metrics.update(degree_distribution)
    
    return metrics


#example (from Graph_pipeline import *)

here = Path(__file__).resolve().parent
folder = here
output_csv = folder / "output.csv"

# Graph pipeline parameters
SUPER_PIXEL_SIZE = 2
MIN_COLUMN_SIZE = 2
MIN_LOOP_SIZE = 3
CLEAN_LOOPS = True
CLEAN_TWO_EDGE_NODE = True

# get_graph expects 1 = walls, 0 = tunnels.
# Set to False if True in final_grids.bin represents tunnels instead of walls.
WALLS_ARE_TRUE = False


def read_grids():
    """Yield (row, grid) for every run: row is a dict of its parameters, grid a bool array (size, size)."""
    with open(folder / "sensitivity_summary.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    with open(folder / "final_grids.bin", "rb") as blobs:
        for row in sorted(rows, key=lambda r: int(r["grid_offset"])):  # file order is fastest
            blobs.seek(int(row["grid_offset"]))
            size = int(row["grid_size"])
            bits = np.unpackbits(
                np.frombuffer(zlib.decompress(blobs.read(int(row["grid_bytes"]))), np.uint8)
            )
            yield row, bits[: size * size].reshape(size, size).astype(bool)


def analyze_sweep():
    results = []
    param_cols = []
    metric_cols = []
    max_degree = 0
    has_degree_zero = False

    for idx, (row, grid) in enumerate(read_grids(), start=1):
        if not param_cols:
            param_cols = list(row.keys())
        image = grid.astype(np.uint8) if WALLS_ARE_TRUE else (~grid).astype(np.uint8)
        graph, image_expanded,chambers_expanded = get_graph(
            image,
            MIN_COLUMN_SIZE=MIN_COLUMN_SIZE,
            SUPER_PIXEL_SIZE=SUPER_PIXEL_SIZE,
            CLEAN_LOOPS=CLEAN_LOOPS,
            MIN_LOOP_SIZE=MIN_LOOP_SIZE,
            CLEAN_TWO_EDGE_NODE=CLEAN_TWO_EDGE_NODE,
        )
        metrics = calculate_network_metrics(graph, SUPER_PIXEL_SIZE=SUPER_PIXEL_SIZE)

        # Track non-degree metric columns and the highest degree seen so far
        for key in metrics:
            if key.startswith("degree_") and key.endswith("_frac"):
                deg = int(key[len("degree_") : -len("_frac")])
                if deg == 0:
                    has_degree_zero = True
                if deg > max_degree:
                    max_degree = deg
            elif key not in metric_cols:
                metric_cols.append(key)

        results.append({**row, **metrics})

        if idx % 25 == 0:
            print(f"Processed {idx} snapshots...")

    if not results:
        print("No snapshots found.")
        return

    # Build contiguous degree columns from 1 (or 0 if isolated nodes occurred) up to max_degree
    start_deg = 0 if has_degree_zero else 1
    degree_cols = [f"degree_{k}_frac" for k in range(start_deg, max_degree + 1)]
    fieldnames = param_cols + metric_cols + degree_cols

    with open(output_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, restval="")
        writer.writeheader()
        for entry in results:
            # Fill missing degree columns with 0.0 without turning missing non-degree metrics into 0
            for col in degree_cols:
                entry.setdefault(col, 0.0)
            writer.writerow(entry)

    print(f"Saved {len(results)} rows to {output_csv} (max degree: {max_degree}).")


if __name__ == "__main__":
    analyze_sweep()