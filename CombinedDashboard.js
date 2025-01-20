<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Forex Dashboard</title>
    <!-- Tailwind CSS -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- React -->
    <script src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
    <script src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
    <!-- Recharts -->
    <script src="https://unpkg.com/recharts/umd/Recharts.min.js"></script>
    <!-- Babel para JSX -->
    <script src="https://unpkg.com/babel-standalone@6/babel.min.js"></script>
</head>
<body class="bg-gray-50 p-6">
    <div id="root"></div>

    <script type="text/babel">
        const { useState, useEffect } = React;
        const { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } = Recharts;

        function Card({ children, className = "" }) {
            return (
                <div className={`bg-white rounded-lg shadow p-4 ${className}`}>
                    {children}
                </div>
            );
        }

        function CardHeader({ children }) {
            return <div className="mb-2">{children}</div>;
        }

        function CardTitle({ children }) {
            return <h3 className="text-lg font-semibold">{children}</h3>;
        }

        function CardContent({ children }) {
            return <div>{children}</div>;
        }

        function Dashboard() {
            const [realTimeData, setRealTimeData] = useState([]);
            const [predictionData, setPredictionData] = useState([]);
            const [currentStats, setCurrentStats] = useState({
                max: 0,
                min: 0,
                avg: 0
            });

            useEffect(() => {
                const fetchRealTimeData = async () => {
                    try {
                        const response = await fetch('http://192.168.0.34:5000/data');
                        const data = await response.json();
                        
                        setRealTimeData(prevData => {
                            const newData = [...prevData, {
                                time: data.time,
                                price: data.value,
                                timestamp: data.timestamp
                            }];
                            
                            if (newData.length > 100) {
                                return newData.slice(-100);
                            }
                            return newData;
                        });
                    } catch (error) {
                        console.error('Error fetching real-time data:', error);
                    }
                };

                const interval = setInterval(fetchRealTimeData, 1000);
                return () => clearInterval(interval);
            }, []);

            useEffect(() => {
                const fetchPredictions = async () => {
                    try {
                        const response = await fetch('http://192.168.0.34:5001/predictions');
                        const data = await response.json();
                        setPredictionData(data.predictions.map((price, index) => ({
                            time: data.timestamps[index],
                            price,
                            confidence: data.confidence[index]
                        })));
                    } catch (error) {
                        console.error('Error fetching predictions:', error);
                    }
                };

                const interval = setInterval(fetchPredictions, 5000);
                return () => clearInterval(interval);
            }, []);

            useEffect(() => {
                const fetchStats = async () => {
                    try {
                        const response = await fetch('http://192.168.0.34:5000/stats');
                        const data = await response.json();
                        setCurrentStats(data);
                    } catch (error) {
                        console.error('Error fetching stats:', error);
                    }
                };

                const interval = setInterval(fetchStats, 5000);
                return () => clearInterval(interval);
            }, []);

            return (
                <div className="max-w-7xl mx-auto space-y-6">
                    <h1 className="text-3xl font-bold text-center mb-8">Forex Trading Dashboard</h1>
                    
                    {/* Panel Superior */}
                    <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                        <Card>
                            <CardHeader>
                                <CardTitle>Precio Actual</CardTitle>
                            </CardHeader>
                            <CardContent>
                                <div className="text-2xl font-bold">
                                    {realTimeData.length > 0 ? realTimeData[realTimeData.length - 1].price.toFixed(5) : '--'}
                                </div>
                            </CardContent>
                        </Card>
                        <Card>
                            <CardHeader>
                                <CardTitle>Máximo</CardTitle>
                            </CardHeader>
                            <CardContent>
                                <div className="text-2xl font-bold text-green-600">
                                    {currentStats.max.toFixed(5)}
                                </div>
                            </CardContent>
                        </Card>
                        <Card>
                            <CardHeader>
                                <CardTitle>Mínimo</CardTitle>
                            </CardHeader>
                            <CardContent>
                                <div className="text-2xl font-bold text-red-600">
                                    {currentStats.min.toFixed(5)}
                                </div>
                            </CardContent>
                        </Card>
                        <Card>
                            <CardHeader>
                                <CardTitle>Promedio</CardTitle>
                            </CardHeader>
                            <CardContent>
                                <div className="text-2xl font-bold text-blue-600">
                                    {currentStats.avg.toFixed(5)}
                                </div>
                            </CardContent>
                        </Card>
                    </div>

                    {/* Gráfico de Precio Real */}
                    <Card>
                        <CardHeader>
                            <CardTitle>Precio en Tiempo Real</CardTitle>
                        </CardHeader>
                        <CardContent>
                            <div className="h-96">
                                <ResponsiveContainer width="100%" height="100%">
                                    <LineChart data={realTimeData}>
                                        <CartesianGrid strokeDasharray="3 3" />
                                        <XAxis dataKey="time" />
                                        <YAxis domain={['auto', 'auto']} />
                                        <Tooltip />
                                        <Legend />
                                        <Line 
                                            type="monotone" 
                                            dataKey="price" 
                                            stroke="#2563eb" 
                                            dot={false}
                                            name="Precio Real"
                                        />
                                    </LineChart>
                                </ResponsiveContainer>
                            </div>
                        </CardContent>
                    </Card>

                    {/* Gráfico de Predicciones */}
                    <Card>
                        <CardHeader>
                            <CardTitle>Predicciones</CardTitle>
                        </CardHeader>
                        <CardContent>
                            <div className="h-96">
                                <ResponsiveContainer width="100%" height="100%">
                                    <LineChart data={predictionData}>
                                        <CartesianGrid strokeDasharray="3 3" />
                                        <XAxis dataKey="time" />
                                        <YAxis domain={['auto', 'auto']} />
                                        <Tooltip />
                                        <Legend />
                                        <Line 
                                            type="monotone" 
                                            dataKey="price" 
                                            stroke="#10b981" 
                                            dot={false}
                                            name="Predicción"
                                        />
                                        <Line 
                                            type="monotone" 
                                            dataKey="confidence" 
                                            stroke="#6366f1" 
                                            dot={false}
                                            strokeDasharray="5 5"
                                            name="Confianza"
                                        />
                                    </LineChart>
                                </ResponsiveContainer>
                            </div>
                        </CardContent>
                    </Card>
                </div>
            );
        }

        // Renderizar la aplicación
        ReactDOM.render(<Dashboard />, document.getElementById('root'));
    </script>
</body>
</html>