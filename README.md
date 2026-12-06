# Automated Detection and Classification of Maxillofacial Bone Tumors on CBCT

Web interface for an AI decision-support system that analyzes CBCT (Cone Beam CT) scans of odontogenic and maxillofacial lesions.

>[!NOTE]
> We assume that you have npm and python installed
 
### Install and run
 
```bash
# frontend
npm install
npm run dev              

uvicorn main:app --reload
#backend

```
 
### Environment variables
 
| Variable          | Default                     | Description              |
|-------------------|-----------------------------|--------------------------|
| `VITE_API_URL`    | `http://localhost:8000/api` | Base URL of the REST API |
| `VITE_STOMP_URL`  | `ws://localhost:8000/ws`    | STOMP WebSocket endpoint |

### Download the weights
[Link to weights](backend/weights/readme.md)
 