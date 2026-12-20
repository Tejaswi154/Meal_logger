from pocketflow import Flow
from nodes import AnalyzeMealNode, LogAndReply
def create_meal_flow():
    analyze_node=AnalyzeMealNode(max_retries=2, wait=2)
    log_node=LogAndReply()

    #connect nodes 1 and 2
    analyze_node >> log_node
    return Flow(start=analyze_node)
if __name__ == "__main__":
    flow = create_meal_flow()

    shared_data = {
        "user_text": "2 pesara dosas, 100g homemade paneer, 1 carrot, 1 tsp oil",
        "image_path": None,
        "targets": {"calories": 1800, "protein": 95.0, "fiber": 30.0},
    }

    flow.run(shared_data)
    print(shared_data["reply"])
