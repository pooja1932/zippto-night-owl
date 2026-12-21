# Zippto Night Owl

Explore delivery economics across four cities in the eight weeks after launch.

## Windows quick start

1. Extract the entire project ZIP. Keep data/source.zip compressed.
2. Install Python 3.12 if needed. Select the option to add Python to PATH.
3. Double-click start.bat. The first run installs dependencies over the internet.
4. Open the local address printed by Streamlit. Keep the terminal open. Press Ctrl+C to stop.

## From the project terminal

    python -m pip install -r requirements.txt
    python analysis.py
    python check.py
    python -m streamlit run app.py

The analysis uses Python's built-in SQLite. It loads the competition archive, checks unique IDs and joins, and regenerates sql/ and reports/Zippto-answers.md. Edit analysis.py to change the queries. The app reads this same code. Restart after changing data or analysis.

## Reproduce the main result

Select Night. Expect 29,343 deliveries, ₹−21.52 margin per order and 85.72% repeat customers. Select Hyderabad to see ₹−52.14. The SQL tab always shows the original question scope.

The cost calculation charges 16 stores for 56 nights. The dashboard spreads each charge across the corresponding orders before filtering. All 896 store-nights have deliveries in v1.1. The SQL answers include fixed costs even for empty nights. The dashboard checks its total against SQL and stops if they differ.

## Before submission

This is a local working project. The original archive is excluded from Git. Do not upload the entire project ZIP publicly. For deployment, supply data/source.zip separately on the host or prepare an approved data source. A fresh Git clone alone lacks the dataset.

Complete the data-quality audit, experiment uncertainty and weekly analysis, CFO memo, report and AI verification log. Verify the deployed link independently.
