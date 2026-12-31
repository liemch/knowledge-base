from fastapi import FastAPI

app = FastAPI()


@app.get("/items")
def list_items():
    return []


@app.post("/items")
def create_item():
    return {}


@app.get("/items/{item_id}")
def get_item(item_id: int):
    return {}


@app.put("/items/{item_id}")
def update_item(item_id: int):
    return {}


@app.delete("/items/{item_id}")
def delete_item(item_id: int):
    return None
