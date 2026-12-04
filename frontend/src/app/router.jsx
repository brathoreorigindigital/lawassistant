import { createBrowserRouter } from "react-router-dom";
import { App } from "../App";
import { LegalResearchPage } from "../pages/LegalResearchPage";
import { HistoryPage } from "../pages/HistoryPage";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      {
        index: true,
        element: <LegalResearchPage />,
      },
      {
        path: "history",
        element: <HistoryPage />,
      },
    ],
  },
]);