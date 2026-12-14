Generate actual live samples from the repository root:

```powershell
python main.py "Data Analyst, Bangalore" --out samples/clear
python main.py "Engineer, Texas" --out samples/ambiguous
```

Answer the second run's clarifying questions. Check that `clear/questions.json` contains `[]`, that `ambiguous/questions.json` records actual questions and answers, and that both briefs contain real evidence and source attribution. No fabricated sample data is provided.
