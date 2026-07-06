from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_check():
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'healthy'


def test_upload_imports_and_reports_summary(tmp_path):
    customer_csv = tmp_path / 'customer.csv'
    customer_csv.write_text(
        'customer_id,name,age,city,state\nC1,Alice,30,New York,NY\nC2,Bob,17,Los Angeles,CA\n',
        encoding='utf-8',
    )

    policy_csv = tmp_path / 'policy.csv'
    policy_csv.write_text(
        'policy_id,customer_id,issue_date,coverage_limit\nP1,C1,2020-01-01,10000\nP2,C2,2021-01-01,5000\n',
        encoding='utf-8',
    )

    claims_csv = tmp_path / 'claims.csv'
    claims_csv.write_text(
        'claim_id,policy_id,claim_date,loss_date,loss_amount,cause\nCL1,P1,2022-01-10,2022-01-05,1000,Fire\nCL2,P2,2022-02-01,2022-01-20,500,Flood\n',
        encoding='utf-8',
    )

    with client as test_client:
        response = test_client.post(
            '/upload',
            files={
                'customer_file': ('customer.csv', customer_csv.open('rb'), 'text/csv'),
                'policy_file': ('policy.csv', policy_csv.open('rb'), 'text/csv'),
                'claims_file': ('claims.csv', claims_csv.open('rb'), 'text/csv'),
            },
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload['inserted'] >= 2
    assert payload['rejected'] >= 0
