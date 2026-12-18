"""Tests for Document Management Module (Scenarios 3, 10, 11, 13)."""

from datetime import date, timedelta
import pytest


def test_user_can_add_edit_and_delete_document(client, auth):
    """Scenario 3: A user can add, edit and delete a document."""
    auth.register(name="User A", email="usera@example.com", password="password123", confirm_password="password123")
    auth.login(email="usera@example.com", password="password123")

    today = date.today()
    expiry_str = (today + timedelta(days=90)).strftime("%Y-%m-%d")
    issue_str = (today - timedelta(days=30)).strftime("%Y-%m-%d")

    # 1. Add document
    add_res = client.post(
        "/documents/add",
        data={
            "document_name": "International Passport",
            "document_type": "Passport",
            "document_number": "P12345678",
            "issue_date": issue_str,
            "expiry_date": expiry_str,
            "notes": "Kept in safe deposit box",
        },
        follow_redirects=True,
    )
    assert add_res.status_code == 200
    assert b"Document &#39;International Passport&#39; added successfully!" in add_res.data or b"International Passport" in add_res.data

    # 2. View documents list
    list_res = client.get("/documents")
    assert b"International Passport" in list_res.data
    assert b"P12345678" in list_res.data
    assert b"Passport" in list_res.data

    # 3. Edit document
    # Get document id from list page or database query
    new_expiry_str = (today + timedelta(days=15)).strftime("%Y-%m-%d")
    edit_res = client.post(
        "/documents/edit/1",
        data={
            "document_name": "Updated Passport",
            "document_type": "Passport",
            "document_number": "P12345678-UPDATED",
            "issue_date": issue_str,
            "expiry_date": new_expiry_str,
            "notes": "Urgent renewal needed",
        },
        follow_redirects=True,
    )
    assert edit_res.status_code == 200
    assert b"Updated Passport" in edit_res.data
    assert b"P12345678-UPDATED" in edit_res.data

    # 4. Delete document
    del_res = client.post("/documents/delete/1", follow_redirects=True)
    assert del_res.status_code == 200
    assert b"successfully deleted" in del_res.data

    # Verify document no longer appears
    verify_res = client.get("/documents")
    assert b"Updated Passport" not in verify_res.data


def test_cross_user_isolation(client, auth):
    """Scenario 11: One user cannot view, edit or delete another user's documents."""
    # Register User 1 and add a document
    auth.register(name="User One", email="user1@example.com", password="password123", confirm_password="password123")
    auth.login(email="user1@example.com", password="password123")

    today_str = (date.today() + timedelta(days=40)).strftime("%Y-%m-%d")
    client.post(
        "/documents/add",
        data={
            "document_name": "User 1 Secret Will",
            "document_type": "Other",
            "document_number": "SEC-001",
            "expiry_date": today_str,
        },
        follow_redirects=True,
    )
    auth.logout()

    # Register User 2
    auth.register(name="User Two", email="user2@example.com", password="password123", confirm_password="password123")
    auth.login(email="user2@example.com", password="password123")

    # User 2 views /documents list -> User 1's doc must NOT be visible
    docs_res = client.get("/documents")
    assert b"User 1 Secret Will" not in docs_res.data

    # User 2 attempts to edit User 1's document (id=1)
    edit_res = client.get("/documents/edit/1", follow_redirects=True)
    assert b"Document not found or access denied" in edit_res.data

    # User 2 attempts to post an edit to User 1's document (id=1)
    post_edit_res = client.post(
        "/documents/edit/1",
        data={
            "document_name": "Hacked Doc",
            "document_type": "Other",
            "expiry_date": today_str,
        },
        follow_redirects=True,
    )
    assert b"Document not found or access denied" in post_edit_res.data

    # User 2 attempts to delete User 1's document (id=1)
    del_res = client.post("/documents/delete/1", follow_redirects=True)
    assert b"Document not found or access denied" in del_res.data


def test_search_filter_and_sort(client, auth):
    """Scenario 10: Search, filtering and sorting return the expected documents."""
    auth.register(name="Filter User", email="filter@example.com", password="password123", confirm_password="password123")
    auth.login(email="filter@example.com", password="password123")

    today = date.today()
    d1_exp = (today + timedelta(days=60)).strftime("%Y-%m-%d")  # Valid
    d2_exp = (today + timedelta(days=10)).strftime("%Y-%m-%d")  # Expiring Soon
    d3_exp = (today - timedelta(days=10)).strftime("%Y-%m-%d")  # Expired

    # Add 3 distinct documents
    client.post("/documents/add", data={"document_name": "Alpha Passport", "document_type": "Passport", "expiry_date": d1_exp}, follow_redirects=True)
    client.post("/documents/add", data={"document_name": "Beta Insurance", "document_type": "Vehicle insurance", "expiry_date": d2_exp}, follow_redirects=True)
    client.post("/documents/add", data={"document_name": "Gamma Licence", "document_type": "Driving licence", "expiry_date": d3_exp}, follow_redirects=True)


    # 1. Search by name "Alpha"
    res_search = client.get("/documents?search=Alpha")
    assert b"Alpha Passport" in res_search.data
    assert b"Beta Insurance" not in res_search.data
    assert b"Gamma Licence" not in res_search.data

    # 2. Filter by Category "Vehicle insurance"
    res_cat = client.get("/documents?type=Vehicle+insurance")
    assert b"Beta Insurance" in res_cat.data
    assert b"Alpha Passport" not in res_cat.data

    # 3. Filter by Status "Valid"
    res_status = client.get("/documents?status=Valid")
    assert b"Alpha Passport" in res_status.data
    assert b"Beta Insurance" not in res_status.data
    assert b"Gamma Licence" not in res_status.data

    # 4. Filter by Status "Expired"
    res_expired = client.get("/documents?status=Expired")
    assert b"Gamma Licence" in res_expired.data
    assert b"Alpha Passport" not in res_expired.data


def test_empty_database_and_user_with_no_documents(client, auth):
    """Scenario 13: The application handles an empty database and a user with no documents."""
    auth.register(name="Clean User", email="clean@example.com", password="password123", confirm_password="password123")
    auth.login(email="clean@example.com", password="password123")

    # Dashboard should show zeroes and friendly empty state
    dash_res = client.get("/dashboard")
    assert dash_res.status_code == 200
    assert b"No Documents Yet" in dash_res.data
    assert b"All Caught Up!" in dash_res.data
    assert b'id="statTotalVal">0<' in dash_res.data

    # Documents list should display empty state without crashing
    docs_res = client.get("/documents")
    assert docs_res.status_code == 200
    assert b"No Matching Documents Found" in docs_res.data
