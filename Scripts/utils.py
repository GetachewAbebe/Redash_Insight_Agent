import pandas as pd
import psycopg2
from sqlalchemy import create_engine

def run_sql_query(connection_params: dict, query: str) -> None:
    connection = None
    cursor = None
    try:
        connection = psycopg2.connect(**connection_params)

        # Create a cursor
        cursor = connection.cursor()

        # Execute the SQL query
        cursor.execute(query)

        # Commit the transaction
        connection.commit()

        # Log success
        print("Log success")

    except Exception as e:
        print("Log the error: ", e)
    finally:
        # Close the cursor and connection
        if cursor:
            cursor.close()
        if connection:
            connection.close()

    return None

def populate_dataframe_to_database(connection_params: dict, df: pd.DataFrame, table_name:str) -> None:
    engine = None
    try:
        # Extract connection parameters
        db_url = f"postgresql+psycopg2://{connection_params['user']}:{connection_params['password']}@{connection_params['host']}:{connection_params['port']}/{connection_params['database']}"

        # Create database connection
        engine = create_engine(db_url, echo=False)


        # Insert DataFrame into the database
        df.to_sql(name=table_name, con=engine, if_exists='replace', index=False)

        # Log information
        print(f"Inserted {len(df)} rows into the database table {table_name}.")

    except Exception as e:
        # Log the error
        print(f"Error inserting data into the database: {e}")

    finally:
        # Close the connection
        if engine:
            engine.dispose()

    return None

def read_export(path: str) -> pd.DataFrame:
    """Read a YouTube Studio export, filling blank numbers with 0 and leaving blank text empty."""
    # Only blanks are missing values: the default settings would also drop "NA", the code for Namibia.
    df = pd.read_csv(path, keep_default_na=False, na_values=[""])
    numeric_columns = df.select_dtypes("number").columns
    df[numeric_columns] = df[numeric_columns].fillna(0)
    return df

def drop_total_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Drop the rows that YouTube Studio adds around the data: "Total" and "Showing top 500 results"."""
    first_column = df.iloc[:, 0].astype("string").fillna("")
    is_extra = (first_column == "Total") | first_column.str.match(r"Showing top \d+ results")
    return df[~is_extra].reset_index(drop=True)

def merge_totals(df: pd.DataFrame) -> pd.DataFrame:
    """Collapse the repeated daily totals from each export into one row per date."""
    return df.groupby("Date", as_index=False).first()

def add_missing_days(table: pd.DataFrame, totals: pd.DataFrame) -> pd.DataFrame:
    """Add the days that YouTube Studio leaves out of its 500-row daily export, with only their views."""
    missing = totals.loc[~totals["Date"].isin(table["Date"]), ["Date", "Views"]]
    return pd.concat([table, missing], ignore_index=True).sort_values("Date", ignore_index=True)

def describe_table_query(df: pd.DataFrame, table_name: str) -> str:
    """Return SQL that notes what a row means. Redash passes the note to the chat model."""
    if table_name.endswith("_chart_data"):
        totals_table = table_name.replace("_chart_data", "_table_data")
        note = f"DAILY rows, only for questions about dates or trends. Otherwise use {totals_table}"
    elif table_name == "viewership_by_date_table_data":
        note = "DAILY rows for the whole channel. Watch time and view duration are missing for the oldest days"
    elif df.columns[0] == "Date":
        note = "DAILY rows for the whole channel"
    else:
        note = f"TOTALS for each {df.columns[0].lower()}, already added up"
    return f'''COMMENT ON COLUMN {table_name}."{df.columns[0]}" IS '{note}';'''

def create_table_query(df: pd.DataFrame, table_name: str) -> str:
    try:
        # Dictionary to map column names to PostgreSQL data types
        data_type_mapping = {
            'int64': 'INTEGER',
            'float64': 'DOUBLE PRECISION',
            'object': 'TEXT',
            'datetime64[ns]': 'DATE'  # Explicitly add datetime type
            # Add more data types as needed
        }

        # Generate column definitions for the CREATE TABLE query
        column_definitions = ', '.join([f'"{column}" {data_type_mapping.get(str(df[column].dtype), "TEXT")}' for column in df.columns])

        # Determine the primary key based on the data types
        primary_key_columns = ['"' + df.columns[0] + '"']

        if table_name in ['viewership_by_date_table_data', "totals_table_data"]:
            primary_key_columns = ['"' + df.columns[0] + '"']

        elif df.columns[0] == "Date":
            primary_key_columns.append('"' + df.columns[1] + '"')

        # Create the primary key constraint
        primary_key_constraint = f'PRIMARY KEY ({", ".join(primary_key_columns)})'

        # Create the full CREATE TABLE query
        create_table_query = f'''
            CREATE TABLE IF NOT EXISTS {table_name} (
                {column_definitions},
                {primary_key_constraint}
            );
        '''
        return create_table_query

    except Exception as e:
        # Log the error
        print(f"Error creating table query: {e}")
        return ''
