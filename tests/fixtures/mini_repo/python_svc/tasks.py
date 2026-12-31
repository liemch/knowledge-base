from celery import Celery

app = Celery("tasks")


@app.task
def send_email(to: str, subject: str):
    pass


@app.task()
def process_payment(order_id: int):
    pass
