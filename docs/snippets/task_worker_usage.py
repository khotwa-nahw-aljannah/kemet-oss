from app.task_worker import TaskWorker

worker = TaskWorker(
    handlers={
        "example": example_handler,
    },
)

await worker.run_forever()