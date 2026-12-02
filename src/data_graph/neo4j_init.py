from neo4j import GraphDatabase

from src.settings import settings

neo4j_driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))

#定义一个删除neo4j所有数据的方法
def delete_all_data():
    with neo4j_driver as driver:
        driver.execute_query("match (n)-[p]->(m) detach delete n,p,m")

if __name__ == '__main__':
    from src.logging_config import setup_logging

    setup_logging()
    delete_all_data()
