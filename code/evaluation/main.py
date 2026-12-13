from evaluation_engine import evaluate

if __name__ == "__main__":
    errors, verdicts = evaluate()
    print(f"{len(verdicts)} cases; global errors={errors}; failed={sum(bool(x) for _, x in verdicts)}")
