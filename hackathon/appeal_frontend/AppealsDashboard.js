import React, { useState, useEffect } from 'react';
import axios from 'axios';

/**
 * AutoAuth Appeals Dashboard
 * Provides clinical review, draft editing, and submission to payer portals.
 */
const AppealsDashboard = () => {
    // 1. State Management (Simplified for demo)
    const [deniedCases, setDeniedCases] = useState([
        { id: "REQ-7781", patient: "John Doe", payer: "Aetna", status: "Denied", code: "MN-04" },
        { id: "REQ-9902", patient: "Jane Smith", payer: "Blue Cross", status: "Denied", code: "ST-22" }
    ]);
    const [activeCase, setActiveCase] = useState(null);
    const [appealLetter, setAppealLetter] = useState("");
    const [isLoading, setIsLoading] = useState(false);
    const [isSubmitted, setIsSubmitted] = useState(false);

    // 2. Automated Backend Appeal Retrieval
    const handleCaseSelect = async (requestId) => {
        setIsLoading(true);
        setActiveCase(requestId);
        try {
            // Trigger backend-only auto-generation loop on first select
            // In a real system, this happens automatically on denial
            const response = await axios.get(`http://localhost:8006/appeal/case/${requestId}`);
            setAppealLetter(response.data.generated_letter);
        } catch (error) {
            console.error("Error retrieving appeal draft:", error);
            // Fallback mock letter for demo
            setAppealLetter("Error retrieving appeal. Please check backend service on port 8006.");
        } finally {
            setIsLoading(false);
        }
    };

    // 3. Clinical Submission to Payer
    const handleSubmitAppeal = async () => {
        setIsLoading(true);
        try {
            await axios.post('http://localhost:8006/appeal/submit', {
                request_id: activeCase,
                final_letter_content: appealLetter,
                submitted_by: "Dr. Admin"
            });
            setIsSubmitted(true);
        } catch (error) {
            console.error("Submission failed:", error);
        } finally {
            setIsLoading(false);
        }
    };

    // 4. UI Components (Simplified Styling)
    const styles = {
        container: { display: "flex", gap: "20px", padding: "40px", backgroundColor: "#f9fbfd", minHeight: "100vh", fontFamily: "'Inter', sans-serif" },
        sidebar: { flex: "1", background: "#fff", borderRadius: "12px", padding: "20px", boxShadow: "0 4px 12px rgba(0,0,0,0.05)" },
        preview: { flex: "2", background: "#fff", borderRadius: "12px", padding: "40px", border: "1px solid #e2e8f0" },
        listHeader: { fontSize: "18px", fontWeight: "bold", marginBottom: "20px", color: "#1a202c" },
        caseItem: { padding: "15px", borderRadius: "8px", border: "1px solid #edf2f7", marginBottom: "10px", cursor: "pointer", transition: "background 0.2s" },
        activeItem: { background: "#ebf8ff", borderColor: "#4299e1" },
        editor: { width: "100%", height: "500px", padding: "20px", fontSize: "14px", lineHeight: "1.6", border: "none", outline: "none", color: "#2d3748" },
        header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "30px" },
        button: { padding: "12px 24px", borderRadius: "8px", background: "#3182ce", color: "#fff", border: "none", fontWeight: "bold", cursor: "pointer" }
    };

    return (
        <div style={styles.container}>
            {/* 1. Sidebar: Denied Cases List */}
            <div style={styles.sidebar}>
                <h2 style={styles.listHeader}>Denied Cases For Review</h2>
                {deniedCases.map(c => (
                    <div 
                        key={c.id} 
                        style={{ ...styles.caseItem, ...(activeCase === c.id ? styles.activeItem : {}) }}
                        onClick={() => handleCaseSelect(c.id)}
                    >
                        <div style={{ fontWeight: "bold" }}>{c.id} - {c.patient}</div>
                        <div style={{ fontSize: "12px", color: "#718096" }}>{c.payer} | Denial: {c.code}</div>
                    </div>
                ))}
            </div>

            {/* 2. Main Panel: Physician-Like Appeal Review */}
            <div style={styles.preview}>
                {!activeCase ? (
                    <div style={{ textAlign: "center", marginTop: "100px", color: "#a0aec0" }}>
                        Select a denied case to review the AI-generated appeal letter.
                    </div>
                ) : (
                    <>
                        <div style={styles.header}>
                            <div>
                                <h1 style={{ fontSize: "24px", color: "#1a202c" }}>Review Appeal: {activeCase}</h1>
                                <p style={{ color: "#718096" }}>AI-Powered clinical justification synthesis complete.</p>
                            </div>
                            <button style={styles.button} onClick={handleSubmitAppeal} disabled={isLoading || isSubmitted}>
                                {isSubmitted ? "SUBMITTED" : (isLoading ? "Syncing..." : "Transmit Appeal")}
                            </button>
                        </div>
                        
                        {isLoading ? (
                            <div style={{ padding: "40px", textAlign: "center" }}>Reprocessing clinical evidence gaps...</div>
                        ) : (
                            <textarea
                                style={styles.editor}
                                value={appealLetter}
                                onChange={(e) => setAppealLetter(e.target.value)}
                            />
                        )}
                        {isSubmitted && (
                            <div style={{ marginTop: "20px", color: "#38a169", fontWeight: "bold" }}>
                                Appeal successfully transmitted back to the payer portal via FHIR DocumentReference.
                            </div>
                        )}
                    </>
                )}
            </div>
        </div>
    );
};

export default AppealsDashboard;
