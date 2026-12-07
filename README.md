# Automated Detection and Classification of Maxillofacial Bone Tumors on CBCT

Web interface for an AI decision-support system that analyzes CBCT (Cone Beam CT) scans of odontogenic and maxillofacial lesions.

### Teaser video 
[![Teaser video](https://img.youtube.com/vi/GPPdc0lJPeI/maxresdefault.jpg)](https://youtu.be/GPPdc0lJPeI)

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

>[!INFO] 
>The meeting with the client took place on the 3'rd of november. It was a one hour meeting where we discussed the project and its requirements. The client provided us with some feedback and suggestions for improvement and informed us that they will provide us with additional data.
 
