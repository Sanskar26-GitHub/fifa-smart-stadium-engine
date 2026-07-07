"""Algorithmic pathfinding tool."""

from collections import deque
from typing import Any, Dict, List, Optional


class StadiumRoutingService:
    """High-performance routing service for stadium operations.

    Maintains an in-memory graph representation of the stadium zones and walkways.
    """

    def __init__(self, graph: Optional[Dict[str, List[str]]] = None) -> None:
        """Initialize the routing service with a stadium topology.

        If no graph is provided, a default stadium topology is used to keep 
        memory overhead minimal (bytes).

        Args:
            graph (Optional[Dict[str, List[str]]]): A mapping of node IDs to lists of connected node IDs.
                Defaults to None, which loads a default stadium topology.
        """
        if graph is None:
            # Default stadium topology mapping gates and internal zones.
            self.graph = {
                "GateA": ["GateB", "GateH", "Zone1"],
                "GateB": ["GateA", "GateC", "Zone1"],
                "GateC": ["GateB", "GateD", "Zone2"],
                "GateD": ["GateC", "GateE", "Zone2"],
                "GateE": ["GateD", "GateF", "Zone3"],
                "GateF": ["GateE", "GateG", "Zone3"],
                "GateG": ["GateF", "GateH", "Zone4"],
                "GateH": ["GateG", "GateA", "Zone4"],
                "Zone1": ["GateA", "GateB", "Zone2", "Zone4"],
                "Zone2": ["GateC", "GateD", "Zone1", "Zone3"],
                "Zone3": ["GateE", "GateF", "Zone2", "Zone4"],
                "Zone4": ["GateG", "GateH", "Zone3", "Zone1"],
            }
        else:
            self.graph = graph

    def _get_utilization(self, gate_id: str, capacities: Dict[str, Any]) -> float:
        """Helper method to parse and calculate capacity utilization.

        Parses capacity data from various potential dictionary structures.

        Args:
            gate_id (str): The identifier of the gate to check.
            capacities (Dict[str, Any]): The dictionary containing capacity information for gates.

        Returns:
            float: The calculated utilization ratio (0.0 to 1.0).
        """
        cap = capacities.get(gate_id)
        if cap is None:
            # If no capacity is reported, assume it's free.
            return 0.0
            
        if isinstance(cap, (int, float)):
            # Assuming raw float representing utilization (e.g., 0.45 for 45%)
            return float(cap)
        elif isinstance(cap, dict):
            # Assuming dict matching SensorTelemetryInput structure
            current = cap.get("current_crowd_count", cap.get("current", 0))
            maximum = cap.get("max_capacity", cap.get("max", 1))
            if maximum <= 0:
                return 1.0  # Avoid division by zero, treat as fully utilized
            return current / maximum
            
        return 1.0  # Default to full if format is unknown

    async def calculate_optimal_evacuation_path(self, congested_gate: str, current_gate_capacities: Dict[str, Any]) -> List[str]:
        """Calculates the shortest path to the nearest adjacent gate under capacity.

        Uses a lightweight Breadth-First Search (BFS) to traverse the in-memory 
        graph, ensuring sub-millisecond execution time to find a gate with 
        capacity utilization under 60%.
        
        Args:
            congested_gate (str): The starting point that is currently congested.
            current_gate_capacities (Dict[str, Any]): The capacity data for all gates.
            
        Returns:
            List[str]: The optimal path as a list of node IDs.
            
        Raises:
            ValueError: If the congested_gate does not exist in the graph.
            RuntimeError: If the node is isolated or no valid gates are found.
        """
        if congested_gate not in self.graph:
            raise ValueError(f"Gate '{congested_gate}' does not exist in the stadium graph.")
            
        if not self.graph[congested_gate]:
            raise RuntimeError(f"Gate '{congested_gate}' is isolated with no connected walkways.")

        # BFS queue stores tuples of (current_node, path_taken)
        queue = deque([(congested_gate, [congested_gate])])
        visited = {congested_gate}
        
        while queue:
            current_node, path = queue.popleft()
            
            # Check if this node is a valid destination gate.
            # It must be a Gate, not the starting node, and under 60% capacity.
            if current_node != congested_gate and "Gate" in current_node:
                utilization = self._get_utilization(current_node, current_gate_capacities)
                if utilization < 0.60:
                    return path
                    
            # Traverse neighbors
            for neighbor in self.graph.get(current_node, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))
                    
        # Exhausted all connected nodes without finding a valid gate
        raise RuntimeError(f"No reachable gates with < 60% capacity found for '{congested_gate}'.")
